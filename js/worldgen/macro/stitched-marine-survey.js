(() => {
    const macro = window.Game.systems.worldgenMacro;
    const VERSION = 2;
    const SOURCE = 'signed_macro_and_regional_v1';

    function buildSurveyGrid(bounds, crust, regional) {
        if (!bounds || !Array.isArray(crust?.landRuns) || !regional?.grid) return undefined;
        const { width, height } = bounds;
        const { grid } = regional;
        if (![width, height, grid.width, grid.height, grid.subdivision].every(n => Number.isSafeInteger(n) && n > 0)
            || ![grid.originX, grid.originY].every(n => Number.isSafeInteger(n) && n >= 0)
            || !Number.isSafeInteger(width * height)
            || (grid.width - 1) % grid.subdivision || (grid.height - 1) % grid.subdivision || grid.originX + (grid.width - 1) / grid.subdivision >= width
            || grid.originY + (grid.height - 1) / grid.subdivision >= height) return undefined;
        const signed = macro.decodeRegionalElevation(regional);
        if (!signed) return undefined;
        const land = new Uint8Array(width * height);
        let end = 0;
        for (const run of crust.landRuns) {
            if (!Array.isArray(run) || run.length !== 2) return undefined;
            const [start, length] = run;
            if (!Number.isSafeInteger(start) || start < end || !Number.isSafeInteger(length) || length < 1
                || start + length > land.length) return undefined;
            end = start + length;
            land.fill(1, start, end);
        }
        return macro.createStitchedWaterGrid({ width, height, threshold: 1, values: land }, { grid, signed }, { routing: false });
    }

    function checksum(text) {
        let result = 2166136261;
        for (let i = 0; i < text.length; i += 1) result = Math.imul(result ^ text.charCodeAt(i), 16777619) >>> 0;
        return result;
    }

    function surfaceChecksum(geography) {
        const { worldBounds, continentalCrust, regionalArchipelago } = geography;
        return checksum(JSON.stringify([worldBounds.width, worldBounds.height, continentalCrust.landRuns,
            regionalArchipelago.grid, regionalArchipelago.elevationRaster]));
    }

    function signature(geography, surfaceId, weather) {
        return checksum(JSON.stringify([SOURCE, VERSION, surfaceId, geography.macroSeed,
            geography.macroRoutes.map(({ routeId, type, fromRegion, toRegion }) => [routeId, type, fromRegion, toRegion]),
            geography.marineRouteGeometry.map(({ routeId, legs }) => [routeId,
                legs.map(leg => [leg.fromLandCellIndex, leg.toLandCellIndex, leg.fromWaterCellIndex,
                    leg.toWaterCellIndex, leg.vertices, leg.travelMacroCells])]),
            weather.map(row => [row.routeId, row.cellVisits, row.travelMacroCells, row.stormMean,
                row.referenceStormMean, row.seasonalityMean])]));
    }

    function validLeg(leg, grid) {
        const { fromWaterCellIndex: from, toWaterCellIndex: to, fromLandCellIndex, toLandCellIndex, vertices } = leg || {};
        if (![from, to, fromLandCellIndex, toLandCellIndex].every(n => Number.isSafeInteger(n) && n >= 0 && n < grid.offset)
            || !Array.isArray(vertices) || !vertices.length || vertices.length > grid.wet.length
            || vertices[0] !== grid.anchors[from] || vertices.at(-1) !== grid.anchors[to]
            || !grid.shoreEdge(fromLandCellIndex, from) || !grid.shoreEdge(toLandCellIndex, to)) return false;
        return new Set(vertices).size === vertices.length && vertices.every((cell, index) => grid.validVertex(cell) && grid.wet[cell]
            && (!index || grid.validEdge(vertices[index - 1], cell))) && leg.travelMacroCells === grid.travel(vertices);
    }

    function validateGeometry(geography, grid) {
        const known = new Set((geography.macroRoutes || []).map(route => route.routeId));
        const seen = new Set();
        for (const row of geography.marineRouteGeometry || []) {
            if (!known.has(row?.routeId) || seen.has(row.routeId) || !Array.isArray(row.legs)
                || !row.legs.length || !row.legs.every(leg => validLeg(leg, grid))) {
                return ['Stitched marine geometry has a dry, disconnected or incompatible water leg or landfall.'];
            }
            seen.add(row.routeId);
        }
        return [];
    }

    function validateStitchedMarineGeometry(geography) {
        const { marineRouteSurvey: survey, marineRouteGeometry: rows, macroRoutes, worldBounds, continentalCrust, regionalArchipelago } = geography;
        if (survey?.version !== VERSION || survey.landWaterSource !== SOURCE || !Array.isArray(rows) || !Array.isArray(macroRoutes)
            || macroRoutes.some(row => !row || typeof row.routeId !== 'string')) return ['Stitched marine survey format does not match.'];
        const grid = buildSurveyGrid(worldBounds, continentalCrust, regionalArchipelago);
        if (!grid) return ['Stitched marine route source surfaces are unavailable.'];
        const errors = validateGeometry(geography, grid);
        if (errors.length) return errors;
        const weather = survey.weatherByRoute;
        if (!Array.isArray(weather) || weather.length !== rows.length || weather.some((row, i) => !row || row.routeId !== rows[i].routeId
            || row.cellVisits !== rows[i].legs.reduce((sum, leg) => sum + Math.max(1, leg.vertices.length - 1), 0)
            || row.travelMacroCells !== rows[i].legs.reduce((sum, leg) => sum + leg.travelMacroCells, 0)
            || ![row.stormMean, row.referenceStormMean, row.seasonalityMean].every(n => Number.isFinite(n) && n >= 0 && n <= 1))) {
            return ['Stitched marine weather does not cover the measured water legs.'];
        }
        const surfaceId = surfaceChecksum(geography);
        if (survey.surfaceChecksum !== surfaceId || survey.checksum !== signature(geography, surfaceId, weather)) {
            return ['Stitched marine survey comes from a different surface or route.'];
        }
        return [];
    }

    function measureStitchedWeather(rows, surface, grid, { storm, seasonality, seaClusters }) {
        const { width, height, values } = surface;
        if (storm?.length !== values.length || seasonality?.length !== values.length) {
            throw new Error('Stitched marine survey requires aligned storm and seasonality fields.');
        }
        const reference = new Float64Array(values.length).fill(-1);
        for (const { cellIndices } of seaClusters) {
            const wet = cellIndices.filter(cell => values[cell] <= 0);
            const mean = wet.reduce((sum, cell) => sum + storm[cell], 0) / wet.length;
            for (const cell of wet) reference[cell] = mean;
        }
        let count = 0, sum = 0;
        for (let cell = 0; cell < values.length; cell += 1) {
            if (values[cell] > 0) continue;
            count += 1;
            sum += storm[cell];
        }
        const globalStorm = sum / count;
        const round = n => Math.round(n * 1e6) / 1e6;
        function sample(field, x, y) {
            const left = Math.floor(x), top = Math.floor(y);
            const right = Math.min(width - 1, left + 1), bottom = Math.min(height - 1, top + 1);
            const dx = x - left, dy = y - top;
            return (field[top * width + left] * (1 - dx) + field[top * width + right] * dx) * (1 - dy)
                + (field[bottom * width + left] * (1 - dx) + field[bottom * width + right] * dx) * dy;
        }
        return rows.map(({ routeId, legs }) => {
            let cellVisits = 0, units = 0, travelUnits = 0, stormSum = 0, rhythmSum = 0, referenceSum = 0;
            function measure(x, y, length) {
                const baseline = reference[Math.round(y) * width + Math.round(x)];
                stormSum += sample(storm, x, y) * length;
                rhythmSum += sample(seasonality, x, y) * length;
                referenceSum += (baseline >= 0 ? baseline : globalStorm) * length;
                units += length;
                cellVisits += 1;
            }
            const hasWaterTravel = legs.some(leg => leg.vertices.length > 1);
            for (const { vertices } of legs) {
                let [x, y] = grid.point(vertices[0]);
                if (vertices.length === 1) measure(x, y, Number(!hasWaterTravel));
                for (let i = 1; i < vertices.length; i += 1) {
                    const [u, v] = grid.point(vertices[i]);
                    const midX = (x + u) / 2, midY = (y + v) / 2;
                    const length = grid.stepUnits(vertices[i - 1], vertices[i]);
                    measure(midX, midY, length);
                    travelUnits += length;
                    x = u;
                    y = v;
                }
            }
            return { routeId, cellVisits, travelMacroCells: travelUnits / grid.grid.subdivision,
                stormMean: round(stormSum / units), referenceStormMean: round(referenceSum / units),
                seasonalityMean: round(rhythmSum / units) };
        });
    }

    function surveyStitchedMarineGeometry(geography, surface, weather) {
        const grid = buildSurveyGrid(geography.worldBounds, geography.continentalCrust, geography.regionalArchipelago);
        if (!grid || surface.width !== geography.worldBounds.width || surface.height !== geography.worldBounds.height) {
            throw new Error('Stitched marine route source surfaces are unavailable.');
        }
        const errors = validateGeometry(geography, grid);
        if (errors.length) throw new Error(errors.join(' '));
        const surfaceId = surfaceChecksum(geography);
        const weatherByRoute = measureStitchedWeather(geography.marineRouteGeometry, surface, grid, weather);
        return { version: VERSION, landWaterSource: SOURCE, surfaceChecksum: surfaceId,
            weatherByRoute, checksum: signature(geography, surfaceId, weatherByRoute) };
    }

    Object.assign(macro, { surveyStitchedMarineGeometry, validateStitchedMarineGeometry });
})();
