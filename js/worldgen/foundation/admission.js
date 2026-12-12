(() => {
    const systems = window.Game.systems;
    const macro = systems.worldgenMacro;
    const version = 'geography-admission-v1';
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

    function evaluate({ macroSeed, minimumLandCells, continents, physicalParents, islands, mountains, passages, archipelagos }) {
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
        if (archipelagos.length) {
            minimum('island_capacity', shaped, minimumIslands, raster);
            if (landed < shaped) minimum('open_water_landfall', landed, minimumIslands, raster, ports, 'macroSeafloorFormField');
            if (connected < landed) minimum('marine_connectivity', connected, minimumIslands, raster, ports,
                'regionalArchipelago.waterNetwork.links', 'macroSeafloorFormField');
        }
        return { version, macroSeed, eligible: !reasons.length, reasons, minimumLandCells, continents,
            supportedBodyCount: supported.length, physicalParents, mountains, passages, archipelagos,
            minimumArea, subdivision, minimumIslands, shaped, landed, connected, ...islands };
    }

    function measureAdmission({ surface, regional, topology, geography: g, geographyAdmission }) {
        const crust = g.continentalCrust;
        const measured = macro.publishContinentalCrust(crust, surface);
        requireSource(measured && JSON.stringify(measured.landRuns) === JSON.stringify(crust.landRuns)
            && Array.isArray(topology?.islands), 'Missing or inconsistent final land or coastal sources.');
        const physicalParents = topology.islands.map(row => row.islandId);
        requireSource(Boolean(regional) === Boolean(g.regionalArchipelago)
            && Boolean(regional) === Boolean(g.archipelagoRegions.length)
            && Boolean(regional) === (physicalParents.length >= 2), 'Missing or inconsistent regional source.');
        if (regional) {
            // Records carry the source-backed extent of this archipelago. Re-extract
            // from dry components so a dropped record cannot lower the capacity.
            const { islandRecords, sourcePeaks } = g.regionalArchipelago;
            const extracted = macro.extractRegionalArchipelagoIslands(regional, topology,
                { peaks: sourcePeaks }, surface.width, g.plates);
            const ids = new Set(islandRecords.map(row => row.islandId));
            requireSource(ids.size === extracted.islandRecords.length
                && extracted.islandRecords.every(row => ids.has(row.islandId)), 'Incomplete regional component set.');
        }
        return evaluate({ macroSeed: g.macroSeed, minimumLandCells: macro.getContinentMinimumSize(surface.values.length),
            continents: measured.bodies, physicalParents,
            islands: regional ? measureIslands(g.regionalArchipelago, regional) : { bodies: [], seas: [] },
            mountains: g.mountainSystems.map(row => row.mountainSystemId),
            passages: geographyAdmission.measuredMaritimeChokepointIds,
            archipelagos: g.archipelagoRegions.map(row => row.archipelagoId) });
    }

    systems.worldgenAdmission = Object.freeze({ version, measureAdmission, measureIslands, evaluate });
})();
