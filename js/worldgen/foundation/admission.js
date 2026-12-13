(() => {
    const systems = window.Game.systems;
    const macro = systems.worldgenMacro;
    const historical = 'geography-admission-v1';
    const version = 'geography-admission-v2';
    function assertVersion(value) {
        if (value !== version && value !== historical) throw new RangeError('Unsupported geography admission version.');
    }
    const minimumIslands = 30;
    const subdivision = 8;
    const minimumArea = 0.25;

    function requireSource(ok, message) {
        if (!ok) throw Object.assign(new Error(message), { code: 'ADMISSION_SOURCE_INVALID' });
    }

    // Only the canonical physical archipelago is in scope. The Phase 1 contract
    // verifies complete dry components, disjoint footprints, shore edges and paths.
    // Recheck the correspondence of the ports to open water (including its
    // macro boundary mask, which is not stored in the serialized elevation grid).
    function measureIslands(region, surface) {
        const { grid, waterNetwork, islandRecords } = region;
        const { width } = grid;
        const signed = macro.decodeRegionalElevation(region);
        requireSource(grid.subdivision === subdivision && signed && surface?.coastalBoundary?.length === signed.length
            && surface.grid.width === width && surface.grid.height === grid.height
            && surface.signed.length === signed.length && signed.every((v, i) => v === surface.signed[i]),
        'Incompatible final regional raster or open-water boundary.');
        const open = macro.indexRegionalOpenWater(surface);
        const ports = new Map(waterNetwork.landfalls.map(row => [row.islandId, row]));
        requireSource(ports.size === waterNetwork.landfalls.length, 'Duplicate landfall.');
        const components = new Int32Array(signed.length).fill(-1);
        const queue = new Int32Array(signed.length);
        const seas = new Map();
        const bodies = [];
        for (const island of islandRecords) {
            const { islandId, landRuns, shoreEdges } = island;
            const port = ports.get(islandId);
            const dry = new Set();
            for (const [start, count] of landRuns) {
                for (let i = start; i < start + count; i++) dry.add(i);
            }
            requireSource(macro.validateRegionalIslandSurface(island, dry, grid, signed).length === 0
                && dry.size === island.areaCells && [...dry].every(i => signed[i] > 0), 'Invalid dry body ' + islandId);
            requireSource(Boolean(port) === shoreEdges.some(([, water]) => open[water])
                && (!port || (open[port.waterCell] && dry.has(port.landCell)
                    && shoreEdges.some(([land, water]) => land === port.landCell && water === port.waterCell))),
            'Unresolved or non-marine landfall ' + islandId);
            let square = false, interior = false;
            for (const i of dry) {
                // Boundary-touching bodies are rejected by validateRegionalIslandSurface.
                square ||= dry.has(i + 1) && dry.has(i + width) && dry.has(i + width + 1);
                interior ||= dry.has(i - 1) && dry.has(i + 1) && dry.has(i - width) && dry.has(i + width);
            }
            const eligibleShape = square && interior && dry.size >= minimumArea * subdivision ** 2;
            bodies.push({ islandId, areaCells: dry.size, square, interior, eligibleShape, landfall: port || null });
            if (!port) continue;
            const start = port.waterCell;
            if (components[start] < 0) {
                components[start] = start;
                queue[0] = start;
                let tail = 1;
                for (let i = 0; i < tail; i++) {
                    macro.forEachCardinalNeighbor(queue[i], width, signed.length, cell => {
                        if (open[cell] && components[cell] < 0) {
                            queue[tail++] = cell;
                            components[cell] = start;
                        }
                    });
                }
                seas.set(start, { waterCell: start, eligibleIds: [], transitIds: [] });
            }
            const sea = seas.get(components[start]);
            (eligibleShape ? sea.eligibleIds : sea.transitIds).push(islandId);
        }
        // A missing link must not turn a damaged transport graph into an
        // apparently physical failure. Compare full partitions including transit.
        const roots = new Map([...ports.keys()].map(id => [id, id]));
        function root(id) {
            while (roots.get(id) !== id) id = roots.get(id);
            return id;
        }
        for (const { fromIslandId: a, toIslandId: b } of waterNetwork.links) {
            requireSource(ports.has(a) && ports.has(b)
                && components[ports.get(a).waterCell] === components[ports.get(b).waterCell],
            'Link between separate marine components.');
            roots.set(root(a), root(b));
        }
        for (const { eligibleIds, transitIds } of seas.values()) {
            requireSource(new Set([...eligibleIds, ...transitIds].map(root)).size === 1,
                'Water network omits a measured connection.');
        }
        return { bodies, seas: [...seas.values()] };
    }

    // Count even sub-record outcrops, without granting them ports or gameplay roles.
    // Components on the edge are censored. Do not silently call them islands.
    function surveyExtent(surface) {
        const { grid: { width, height, subdivision: scale }, signed } = surface;
        requireSource(scale === subdivision && width * height === signed.length
            && surface.coastalBoundary?.length === signed.length && signed.every(Number.isFinite),
        'Invalid regional measurement grid.');
        const seen = new Uint8Array(signed.length);
        const queue = new Int32Array(signed.length);
        const open = macro.indexRegionalOpenWater(surface);
        // The measured rectangle has half-area outer rows/columns and quarter-area corners.
        let openWeight = 0, dryWeight = 0;
        for (let i = 0; i < signed.length; i++) {
            const weight = (i < width || i >= signed.length - width ? 0.5 : 1)
                * (i % width === 0 || (i + 1) % width === 0 ? 0.5 : 1);
            if (signed[i] > 0) dryWeight += weight;
            else if (open[i]) openWeight += weight;
        }
        let detached = 0, detachedCells = 0, emergent = 0, area = 0, clipped = 0;
        for (let start = 0; start < signed.length; start++) {
            if (seen[start] || signed[start] <= 0) continue;
            let edge = false, marine = false, size = 1;
            seen[start] = 1;
            queue[0] = start;
            for (let i = 0; i < size; i++) {
                const cell = queue[i];
                edge ||= cell < width || cell >= signed.length - width || !((cell + 1) % width) || !(cell % width);
                macro.forEachCardinalNeighbor(cell, width, signed.length, n => {
                    if (open[n]) marine = true;
                    if (seen[n] || signed[n] <= 0) return;
                    seen[n] = 1;
                    queue[size++] = n;
                });
            }
            if (edge) { clipped++; continue; }
            detached++;
            detachedCells += size;
            if (marine) { emergent++; area += size; }
        }
        return { detached, clipped, emergent, dryArea: dryWeight / scale ** 2,
            openWaterArea: openWeight / scale ** 2, detachedArea: detachedCells / scale ** 2,
            marineIslandArea: area / scale ** 2, envelopeArea: (width - 1) * (height - 1) / scale ** 2 };
    }

    function evaluate({ macroSeed, minimumLandCells, continents, physicalParents, islands, mountains, passages, archipelagos },
        admissionVersion = version) {
        assertVersion(admissionVersion);
        if (admissionVersion === version) {
            requireSource(archipelagos.length ? physicalParents.length >= 2 && islands.extent && islands.bodies.length
                : physicalParents.length < 2 && !islands.extent && !islands.bodies.length && !islands.seas.length,
            'Missing or inconsistent archipelago measurement.');
        }
        const supported = continents.filter(row => 2 * row.largestContinentalPatchCells >= row.landCells);
        const shaped = islands.bodies.filter(row => row.eligibleShape).length;
        const landed = islands.seas.reduce((n, sea) => n + sea.eligibleIds.length, 0);
        const connected = Math.max(0, ...islands.seas.map(sea => sea.eligibleIds.length));
        const reasons = [];
        function minimum(code, actual, required, ...sources) {
            if (actual < required) reasons.push({ code, actual, required, sources });
        }
        const bed = 'finalRelativeElevationField';
        const raster = 'regionalArchipelago.elevationRaster';
        const ports = 'regionalArchipelago.waterNetwork.landfalls';
        minimum('continent_count', continents.length, 2, bed);
        if (supported.length < continents.length) {
            minimum('connected_continental_support', supported.length, 2, bed, 'continentalCrust.sources');
        }
        minimum('mountain_system', mountains.length, 1, 'mountainSystems');
        minimum('measured_maritime_chokepoint', passages.length, 1, 'coastalAccessTopology', 'chokepoints.recordLinks');
        minimum('archipelago', archipelagos.length, 1, 'physicalCoastalTopology.islands', 'archipelagoRegions');
        if (admissionVersion === historical && archipelagos.length) {
            minimum('island_capacity', shaped, minimumIslands, raster);
            if (landed < shaped) minimum('open_water_landfall', landed, minimumIslands, raster, ports, 'macroSeafloorFormField');
            if (connected < landed) minimum('marine_connectivity', connected, minimumIslands, raster, ports,
                'regionalArchipelago.waterNetwork.links', 'macroSeafloorFormField');
        }
        return { version: admissionVersion, macroSeed, eligible: !reasons.length, reasons, minimumLandCells, continents,
            supportedBodyCount: supported.length, physicalParents, mountains, passages, archipelagos,
            minimumArea, subdivision, ...(admissionVersion === historical && { minimumIslands }), shaped, landed, connected,
            bodies: islands.bodies, seas: islands.seas,
            ...(admissionVersion === version && { extent: islands.extent ?? null }) };
    }

    function measureAdmission({ surface, regional, topology, geography: g, geographyAdmission }, admissionVersion = version) {
        assertVersion(admissionVersion);
        requireSource(g?.continentalCrust && surface?.values && geographyAdmission, 'Missing geography evidence.');
        const crust = g.continentalCrust;
        const measured = macro.publishContinentalCrust(crust, surface);
        requireSource(measured && JSON.stringify(measured.landRuns) === JSON.stringify(crust.landRuns)
            && Array.isArray(topology?.islands), 'Missing or inconsistent final land or coastal sources.');
        const physicalParents = topology.islands.map(row => row.islandId);
        requireSource(Boolean(regional) === Boolean(g.regionalArchipelago)
            && Boolean(regional) === Boolean(g.archipelagoRegions.length)
            && Boolean(regional) === (physicalParents.length >= 2), 'Missing or inconsistent regional source.');
        if (regional) {
            requireSource(Array.isArray(g.regionalArchipelago.islandRecords)
                && Array.isArray(g.regionalArchipelago.sourcePeaks)
                && Array.isArray(g.regionalArchipelago.waterNetwork?.links)
                && Array.isArray(g.regionalArchipelago.waterNetwork?.landfalls), 'Missing island or transport evidence.');
            // Records carry the source-backed extent of this archipelago. Re-extract
            // from dry components so a dropped record cannot lower the capacity.
            const { islandRecords, sourcePeaks } = g.regionalArchipelago;
            const extracted = macro.extractRegionalArchipelagoIslands(regional, topology,
                { peaks: sourcePeaks }, surface.width, g.plates);
            const ids = new Set(islandRecords.map(row => row.islandId));
            requireSource(ids.size === islandRecords.length && ids.size === extracted.islandRecords.length
                && extracted.islandRecords.every(row => ids.has(row.islandId)), 'Incomplete regional component set.');
        }
        const islands = regional ? measureIslands(g.regionalArchipelago, regional) : { bodies: [], seas: [] };
        if (regional && admissionVersion === version) {
            islands.extent = surveyExtent(regional);
            requireSource(islands.bodies.length > 0 && islands.extent.detached >= islands.bodies.length,
                'Physical parents without resolved island records.');
        }
        return evaluate({ macroSeed: g.macroSeed, minimumLandCells: macro.getContinentMinimumSize(surface.values.length),
            continents: measured.bodies, physicalParents,
            islands,
            mountains: g.mountainSystems.map(row => row.mountainSystemId),
            passages: geographyAdmission.measuredMaritimeChokepointIds,
            archipelagos: g.archipelagoRegions.map(row => row.archipelagoId) }, admissionVersion);
    }

    // A checkpoint is a measurement log. Replay the decision from its stored
    // carriers, including transit bodies. Physical replay still needs the seed.
    function consistent(row) {
        if (row?.version === historical) return true;
        if (row?.version !== version || !['continents', 'physicalParents', 'mountains', 'passages',
            'archipelagos', 'bodies', 'seas'].every(key => Array.isArray(row[key]))) return false;
        const { bodies, seas, extent } = row;
        if (!Number.isSafeInteger(row.minimumLandCells) || row.minimumLandCells < 1
            || Boolean(row.archipelagos.length) !== (row.physicalParents.length >= 2)) return false;
        if (row.archipelagos.length) {
            if (!bodies.length || !extent || !Number.isInteger(extent.detached) || extent.detached < bodies.length
                || !Number.isInteger(extent.emergent) || extent.emergent < 0 || extent.emergent > extent.detached
                || !Number.isSafeInteger(extent.clipped) || extent.clipped < 0
                || !(Number.isFinite(extent.envelopeArea) && extent.envelopeArea > 0 && extent.openWaterArea >= 0
                    && extent.dryArea + extent.openWaterArea <= extent.envelopeArea
                    && extent.detachedArea <= extent.dryArea && extent.detachedArea * subdivision ** 2 >= extent.detached
                    && extent.marineIslandArea >= 0 && extent.marineIslandArea <= extent.detachedArea)) return false;
        } else if (extent !== null || bodies.length || seas.length) return false;
        const ports = new Map();
        const ids = new Set();
        let recordedCells = 0, portCells = 0;
        for (const body of bodies) {
            if (!body?.islandId || ids.has(body.islandId) || !Number.isInteger(body.areaCells)
                || body.areaCells <= 0 || typeof body.square !== 'boolean' || typeof body.interior !== 'boolean'
                || body.eligibleShape !== (body.square && body.interior && body.areaCells >= minimumArea * subdivision ** 2)) return false;
            ids.add(body.islandId);
            recordedCells += body.areaCells;
            if (body.landfall !== null) {
                if (body.landfall?.islandId !== body.islandId || !Number.isInteger(body.landfall.landCell)
                    || !Number.isInteger(body.landfall.waterCell) || body.landfall.waterCell < 0 || body.landfall.landCell < 0
                    || body.landfall.landCell === body.landfall.waterCell) return false;
                portCells += body.areaCells;
                ports.set(body.islandId, body.eligibleShape);
            }
        }
        // Every marine record is a whole detached component with an open shore.
        // Leave at least one cell for each unrecorded component in each class.
        if (extent) {
            const inland = extent.detached - extent.emergent;
            if (ports.size > extent.emergent || bodies.length - ports.size > inland
                || portCells + extent.emergent - ports.size > extent.marineIslandArea * subdivision ** 2
                || recordedCells - portCells + inland - (bodies.length - ports.size)
                    > (extent.detachedArea - extent.marineIslandArea) * subdivision ** 2) return false;
        }
        const waterCells = new Set();
        for (const sea of seas) {
            if (!Number.isInteger(sea?.waterCell) || sea.waterCell < 0 || waterCells.has(sea.waterCell)
                || !(sea.eligibleIds?.length || sea.transitIds?.length)) return false;
            waterCells.add(sea.waterCell);
            for (const key of ['eligibleIds', 'transitIds']) {
                if (!Array.isArray(sea?.[key])) return false;
                for (const id of sea[key]) {
                    if (ports.get(id) !== (key === 'eligibleIds')) return false;
                    ports.delete(id);
                }
            }
        }
        if (ports.size || row.continents.some(b => !b || !Number.isInteger(b.landCells)
            || b.landCells < row.minimumLandCells || !Number.isInteger(b.largestContinentalPatchCells)
            || b.largestContinentalPatchCells < 0 || b.largestContinentalPatchCells > b.landCells)) return false;
        const rebuilt = evaluate({ ...row, islands: { bodies, seas, extent } });
        return Object.keys(rebuilt).every(key => JSON.stringify(row[key]) === JSON.stringify(rebuilt[key]));
    }

    systems.worldgenAdmission = Object.freeze({ version, historical, assertVersion, consistent,
        measureAdmission, measureIslands, surveyExtent, evaluate });
})();
