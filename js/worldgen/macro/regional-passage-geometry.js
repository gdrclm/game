(() => {
    const macro = window.Game.systems.worldgenMacro;
    const directions = [[1, 0], [0, 1], [1, 1], [1, -1]];
    const bankId = bank => bank.islandId ?? bank.continentId;
    const between = ids => ids.slice().sort().join(':');

    function bankLabels(topology, geography, water) {
        const { width, height } = water.grid;
        const size = width * height;
        const components = new Int32Array(size);
        let id = 0;
        for (let start = 0; start < size; start += 1) {
            if (components[start] || water.wet[water.offset + start]) continue;
            components[start] = ++id;
            const cells = [start];
            for (const cell of cells) {
                macro.forEachCardinalNeighbor(cell, width, size, next => {
                    if (components[next] || water.wet[water.offset + next]) return;
                    components[next] = id;
                    cells.push(next);
                });
            }
        }
        const owners = new Map();
        function assign(component, bank) {
            if (!component || owners.get(component) === null) return;
            const existing = owners.get(component);
            owners.set(component, existing && bankId(existing) !== bankId(bank) ? null : bank);
        }
        for (const bank of [...topology.islands, ...topology.approachShorelines]) {
            for (const index of bank.cellIndices ?? bank.shoreCellIndices) {
                assign(components[water.anchors[index] - water.offset], bank);
            }
        }
        for (const record of geography.islandRecords) {
            const component = components[record.landRuns[0]?.[0]];
            if (!owners.has(component)) assign(component, { islandId: record.islandId });
        }
        return { components, owners };
    }

    function measureRegionalPassages(topology, mask, geography, lanes, routesByEdge, existing) {
        const water = mask.stitchedWater;
        const { width, height, subdivision } = water.grid;
        const { components, owners } = bankLabels(topology, geography, water);
        const limit = Math.min(mask.width, mask.height) * 0.13;
        const existingBanks = new Set(existing.map(row => between([...row.islandIds, row.shoreContinentId].filter(Boolean))));
        const closuresByLane = new Map(lanes.map(lane => [lane.edgeId, []]));
        const witnessedLanes = new Set(existing.map(passage => passage.hybridEdgeId));
        function recordClosure(lane, cells, vertices, alternative) {
            closuresByLane.get(lane.edgeId).push({ cells, vertices, alternative });
            witnessedLanes.add(lane.edgeId);
        }
        // A route can cross several real passages. Keep the closures that
        // affect each lane so candidates on it can be tested in combination.
        for (const passage of existing) {
            const cells = new Set(passage.restrictedCellIndices);
            const changes = macro.measureChangedLanes(mask, lanes, cells);
            for (const lane of lanes) {
                const change = changes.get(lane.edgeId);
                if (change?.endpointsAccessible
                    && (!change.alternative || change.alternative.waterTravelCells > lane.waterTravelCells)) {
                    recordClosure(lane, cells, undefined, change.alternative);
                }
            }
        }
        const portByCell = new Map(topology.ports.map(row => [row.waterCellIndex, row]));
        const portsStayOpen = (cells, vertices) =>
            [...portByCell.keys()].every(cell => water.isTerminal(cell, cells, vertices));
        function firstBank(x, y, dx, dy, steps) {
            for (let stepsAway = 1; stepsAway <= steps; stepsAway += 1) {
                x += dx;
                y += dy;
                if (x < 0 || x >= width || y < 0 || y >= height) return null;
                const cell = y * width + x;
                const component = components[cell];
                if (component) {
                    const bank = owners.get(component);
                    return bank ? { cell, stepsAway, bank } : null;
                }
            }
            return null;
        }
        const selected = [];
        function survey(serial) {
            const lanesForSurvey = () => lanes.filter(lane => serial
                ? closuresByLane.get(lane.edgeId).length > 0 : !witnessedLanes.has(lane.edgeId));
            const laneVertices = new Set(lanesForSurvey().flatMap(lane => lane.measuredWaterPath?.vertices || []));
            const candidates = new Map();
            for (const vertex of laneVertices) {
                if (vertex < water.offset) continue;
                const cell = vertex - water.offset;
                const x = cell % width;
                const y = Math.floor(cell / width);
                for (const [dx, dy] of directions) {
                    const stepDistance = Math.hypot(dx, dy) / subdivision;
                    const steps = Math.floor(limit / stepDistance);
                    const a = firstBank(x, y, -dx, -dy, steps);
                    const b = firstBank(x, y, dx, dy, steps);
                    if (!a || !b || (!a.bank.islandId && !b.bank.islandId) || bankId(a.bank) === bankId(b.bank)) continue;
                    const count = a.stepsAway + b.stepsAway;
                    if (count > steps) continue;
                    const pair = between([bankId(a.bank), bankId(b.bank)]);
                    if (existingBanks.has(pair)) continue;
                    const key = `${pair}:${dx}:${dy}`;
                    const previous = candidates.get(key);
                    if (!previous || count < previous.count || (count === previous.count && a.cell < previous.a.cell)) {
                        const id = `regional_passage_${a.cell}_${b.cell}`;
                        candidates.set(key, { id, pair, a, b, count, stepDistance, step: dx + dy * width });
                    }
                }
            }
            const shortestFirst = [...candidates.values()].sort((a, b) => a.count * a.stepDistance - b.count * b.stepDistance
                || a.a.cell - b.a.cell || a.b.cell - b.b.cell);
            for (const { id, pair, a, b, count, stepDistance, step } of shortestFirst) {
                if (existingBanks.has(pair)) continue;
                const fromShore = water.offset + a.cell;
                const toShore = water.offset + b.cell;
                const restrictedVertices = Array.from({ length: count - 1 }, (_, i) => fromShore + (i + 1) * step);
                const blockedVertices = new Set(restrictedVertices);
                if (!portsStayOpen(undefined, blockedVertices)) continue;
                const span = count * stepDistance;
                const eligibleLanes = lanesForSurvey();
                const changes = macro.measureChangedLanes(mask, eligibleLanes, undefined, { blockedVertices });
                const detours = eligibleLanes.filter(lane => {
                    const change = changes.get(lane.edgeId);
                    if (!change?.endpointsAccessible || (change.alternative
                        && change.alternative.waterTravelCells - lane.waterTravelCells <= span)) return false;
                    return !serial || closuresByLane.get(lane.edgeId).every(previous => {
                        if (!previous.alternative || !change.alternative) return false;
                        const jointVertices = new Set([...blockedVertices, ...(previous.vertices || [])]);
                        if (!portsStayOpen(previous.cells, jointVertices)) return false;
                        const joint = macro.measureChangedLanes(mask, [lane], previous.cells,
                            { blockedVertices: jointVertices }).get(lane.edgeId);
                        const singleDetour = Math.max(previous.alternative.waterTravelCells, change.alternative.waterTravelCells);
                        return joint?.endpointsAccessible && (!joint.alternative
                            || joint.alternative.waterTravelCells - singleDetour > span);
                    });
                });
                if (!detours.length) continue;
                const delay = lane => (changes.get(lane.edgeId).alternative?.waterTravelCells ?? Infinity) / lane.waterTravelCells;
                detours.sort((left, right) => delay(right) - delay(left) || left.edgeId.localeCompare(right.edgeId));
                const lane = detours[0];
                const { fromWaterCellIndex, toWaterCellIndex, vertices } = lane.measuredWaterPath;
                const terminalCellIndices = [fromWaterCellIndex, toWaterCellIndex];
                const banks = [a.bank, b.bank];
                selected.push({
                    passageId: id, surveyMode: 'regional_route_transect', islandGroupId: topology.islandGroupId,
                    islandIds: banks.flatMap(bank => bank.islandId ? [bank.islandId] : []),
                    shoreContinentId: banks.find(bank => bank.continentId)?.continentId,
                    shoreVertices: [fromShore, toShore], restrictedVertices,
                    widthCells: (count - 1) * stepDistance,
                    cellIndex: water.footprint[vertices.find(vertex => blockedVertices.has(vertex))],
                    travelCells: lane.waterTravelCells,
                    bypassTravelCells: changes.get(lane.edgeId).alternative?.waterTravelCells ?? null,
                    terminalCellIndices,
                    seaRegionIds: [...new Set(terminalCellIndices.map(cell => portByCell.get(cell)?.seaRegionId).filter(Boolean))],
                    seaEdgeId: lane.sourceGraphEdgeId, hybridEdgeId: lane.edgeId,
                    affectedHybridEdgeIds: detours.map(row => row.edgeId),
                    routeIds: [...new Set(detours.flatMap(row => routesByEdge.get(row.edgeId)))].sort()
                });
                existingBanks.add(pair);
                for (const detour of detours) {
                    recordClosure(detour, undefined, blockedVertices, changes.get(detour.edgeId).alternative);
                }
            }
        }
        // Preserve established witnesses before looking for serial effects.
        // A section on a previously surveyed lane cannot displace them.
        survey(false);
        survey(true);
        return selected;
    }

    macro.measureRegionalPassages = measureRegionalPassages;
})();
