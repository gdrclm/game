(() => {
    const macro = window.Game.systems.worldgenMacro;
    const MODEL = 'inherited_crust_endmembers_v1';
    const MATERIALS = new Set(['continental', 'oceanic']);

    function buildContinentalCrust(plates, { width, height }) {
        const sources = plates.filter(row => MATERIALS.has(row.plateClass)).map(row => ({
            plateId: row.plateId, material: row.plateClass, x: row.seedPoint.x, y: row.seedPoint.y
        })).sort((a, b) => a.plateId.localeCompare(b.plateId));
        return { version: 1, model: MODEL, width, height, sources };
    }

    function sampleContinentalCrust({ width, height, sources }) {
        const support = new Float64Array(width * height);
        for (let cell = 0; cell < support.length; cell += 1) {
            const x = cell % width;
            const y = Math.floor(cell / width);
            let continental = Infinity;
            let oceanic = Infinity;
            for (const source of sources) {
                const distance = (source.x - x) ** 2 + (source.y - y) ** 2;
                if (source.material === 'continental') continental = Math.min(continental, distance);
                else oceanic = Math.min(oceanic, distance);
            }
            // Equal affinity is transitional. The typed plate seeds supply
            // material endmembers; ownership by a mixed plate supplies neither.
            if (continental === oceanic) support[cell] = 0.5;
            else if (continental === Infinity) support[cell] = 0;
            else if (oceanic === Infinity) support[cell] = 1;
            else {
                const continentDistance = Math.sqrt(continental);
                const oceanDistance = Math.sqrt(oceanic);
                support[cell] = oceanDistance / (continentDistance + oceanDistance);
            }
        }
        return support;
    }

    function encodeLandRuns(land, width) {
        const runs = [];
        for (let cell = 0; cell < land.length; cell += 1) {
            if (!land[cell]) continue;
            const last = runs.at(-1);
            if (cell % width && last && cell === last[0] + last[1]) last[1] += 1;
            else runs.push([cell, 1]);
        }
        return runs;
    }

    function readLandRuns(runs, width, height) {
        if (!Array.isArray(runs)) return null;
        const land = new Array(width * height).fill(0);
        let end = 0;
        for (const run of runs) {
            const [start, count] = Array.isArray(run) && run.length === 2 ? run : [];
            if (!Number.isSafeInteger(start) || start < end || !Number.isSafeInteger(count) || count < 1
                || start + count > land.length || start % width + count > width
                || (start === end && end && start % width)) return null;
            land.fill(1, start, start + count);
            end = start + count;
        }
        return land;
    }

    function measureContinentalBodies(land, support, width, height) {
        const minimumLandCells = macro.getContinentMinimumSize(land.length);
        const major = macro.collectLandWaterComponents(land, width, height, 1)
            .filter(body => body.cellCount >= minimumLandCells);
        const bodyAt = new Int32Array(land.length).fill(-1);
        const byAnchor = major.map((body, index) => {
            for (const cell of body.cells) bodyAt[cell] = index;
            return { anchorCell: body.cells[0], landCells: body.cellCount,
                continentalCells: 0, largestContinentalPatchCells: 0, meanContinentalAffinity: 0 };
        });
        for (const cell of bodyAt.keys()) {
            const index = bodyAt[cell];
            if (index < 0) continue;
            const row = byAnchor[index];
            row.meanContinentalAffinity += support[cell];
            if (support[cell] > 0.5) row.continentalCells += 1;
        }
        const continentalLand = Array.from(bodyAt, (index, cell) => Number(index >= 0 && support[cell] > 0.5));
        for (const patch of macro.collectLandWaterComponents(continentalLand, width, height, 1)) {
            const row = byAnchor[bodyAt[patch.cells[0]]];
            row.largestContinentalPatchCells = Math.max(row.largestContinentalPatchCells, patch.cellCount);
        }
        return byAnchor.map(row => ({ ...row,
            meanContinentalAffinity: Math.round(1e6 * row.meanContinentalAffinity / row.landCells) / 1e6 }));
    }

    function publishContinentalCrust(crust, signedSurface) {
        if (!crust || !signedSurface) return undefined;
        const { width, height } = crust;
        if (signedSurface.width !== width || signedSurface.height !== height
            || signedSurface.values.length !== width * height || signedSurface.values.some(value => !Number.isFinite(value))) {
            throw new Error('Continental crust and the final signed surface have incompatible grids.');
        }
        const land = Array.from(signedSurface.values, value => Number(value > 0));
        return { ...crust, landRuns: encodeLandRuns(land, width), bodies:
            measureContinentalBodies(land, sampleContinentalCrust(crust), width, height) };
    }

    function evaluateContinentalCrust(crust, minimumConnectedFraction) {
        if (!Number.isFinite(minimumConnectedFraction) || minimumConnectedFraction <= 0 || minimumConnectedFraction > 1) {
            throw new RangeError('Expected a positive continental core fraction at most one.');
        }
        const supportedBodies = crust.bodies.filter(body =>
            body.largestContinentalPatchCells / body.landCells >= minimumConnectedFraction);
        return { minimumConnectedFraction, supportedBodies, hasTwoContinentalBodies: supportedBodies.length >= 2 };
    }

    function validateContinentalCrust(geography) {
        const crust = geography.continentalCrust;
        if (crust === undefined) return [];
        const { width, height } = geography.worldBounds || {};
        if (!crust || crust.version !== 1 || crust.model !== MODEL || crust.width !== width || crust.height !== height
            || !Number.isSafeInteger(width) || !Number.isSafeInteger(height) || width < 1 || height < 1
            || !Array.isArray(geography.plates) || !Array.isArray(crust.sources)) return ['Invalid continental-crust carrier.'];
        if (crust.reliefResponse !== undefined && !macro.validateCrustReliefResponse(crust.reliefResponse, geography.macroSeed)) {
            return ['Invalid crust-relief response provenance.'];
        }
        const expected = buildContinentalCrust(geography.plates, { width, height }).sources;
        const matches = (actual, computed, keys) => Array.isArray(actual) && actual.length === computed.length
            && computed.every((row, index) => keys.every(key => actual[index]?.[key] === row[key]));
        if (expected.some(row => !Number.isInteger(row.x) || row.x < 0 || row.x >= width
            || !Number.isInteger(row.y) || row.y < 0 || row.y >= height)
            || !matches(crust.sources, expected, ['plateId', 'material', 'x', 'y'])) {
            return ['Continental-crust sources must resolve to typed tectonic seeds.'];
        }
        const land = readLandRuns(crust.landRuns, width, height);
        if (!land || !matches(crust.bodies, measureContinentalBodies(land, sampleContinentalCrust(crust), width, height),
            ['anchorCell', 'landCells', 'continentalCells', 'largestContinentalPatchCells', 'meanContinentalAffinity'])) {
            return ['Continental-crust body evidence must agree with the spatial material and land carriers.'];
        }
        return [];
    }

    Object.assign(macro, { buildContinentalCrust, sampleContinentalCrust, publishContinentalCrust,
        measureContinentalBodies, evaluateContinentalCrust, validateContinentalCrust });
})();
