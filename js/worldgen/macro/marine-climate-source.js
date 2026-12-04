(() => {
    const macro = window.Game.systems.worldgenMacro;
    const MODEL = 'wet_cluster_climate_v1';
    const FIELDS = ['temperatureColdLoadField', 'wetnessField', 'seasonalityField', 'stormCorridorField'];
    const BIASES = ['temperatureBias', 'humidityBias', 'seasonalityBias'];

    function measureMarineClimate(sea, cluster, surface, climate) {
        if (!cluster || !surface || FIELDS.some(id => climate?.[id]?.values?.length !== surface.values.length)) {
            throw new Error(`Missing climate source grids for ${sea.seaRegionId}.`);
        }
        const wet = [...new Set(cluster.cellIndices)].filter(cell => Number.isFinite(surface.values[cell])
            && surface.values[cell] <= 0).sort((a, b) => a - b);
        if (!wet.length) throw new Error(`No measured wet cells for ${sea.seaRegionId}.`);
        const cellRuns = [];
        for (const cell of wet) {
            const last = cellRuns.at(-1);
            if (last && last[0] + last[1] === cell && cell % surface.width) last[1] += 1;
            else cellRuns.push([cell, 1]);
        }
        const mean = id => {
            const samples = climate[id].values;
            if (wet.some(cell => !Number.isFinite(samples[cell]) || samples[cell] < 0 || samples[cell] > 1)) {
                throw new Error(`Invalid wet climate samples from ${id}.`);
            }
            return Math.round(wet.reduce((sum, cell) => sum + samples[cell], 0) / wet.length * 1e6) / 1e6;
        };
        return macro.createClimateBandRecordSkeleton({
            climateBandId: `climate_marine_${sea.seaRegionId}`, bandType: 'measured_marine',
            seaRegionIds: [sea.seaRegionId],
            ...Object.fromEntries(BIASES.map((key, i) => [key, mean(FIELDS[i])])),
            marineSource: { model: MODEL, seaRegionId: sea.seaRegionId, cellRuns, cellCount: wet.length,
                meanStorm: mean(FIELDS[3]) }
        });
    }

    function validMarineClimateRecord(band) {
        const s = band.marineSource;
        if (s?.model !== MODEL || typeof s.seaRegionId !== 'string' || !s.seaRegionId
            || band.climateBandId !== `climate_marine_${s.seaRegionId}` || band.bandType !== 'measured_marine'
            || band.primaryReliefRegionId !== '' || !Array.isArray(band.reliefRegionIds) || band.reliefRegionIds.length
            || !Array.isArray(band.seaRegionIds) || band.seaRegionIds.length !== 1 || band.seaRegionIds[0] !== s.seaRegionId
            || !Number.isFinite(s.meanStorm) || s.meanStorm < 0 || s.meanStorm > 1
            || !Array.isArray(s.cellRuns) || !s.cellRuns.length) return false;
        let count = 0;
        let end = 0;
        for (const run of s.cellRuns) {
            if (!Array.isArray(run) || run.length !== 2) return false;
            const [start, length] = run;
            if (!Number.isSafeInteger(start) || start < end || !Number.isSafeInteger(length) || length < 1
                || !Number.isSafeInteger(start + length)) return false;
            end = start + length;
            count += length;
        }
        return Number.isSafeInteger(count) && count === s.cellCount;
    }

    function validateMarineClimateSources(geography) {
        const bands = Array.isArray(geography.climateBands)
            ? geography.climateBands.filter(row => row?.marineSource !== undefined) : [];
        if (!bands.length) return [];
        const { width, height } = geography.worldBounds || {};
        const runs = geography.continentalCrust?.landRuns;
        if (!Number.isSafeInteger(width) || width < 1 || !Number.isSafeInteger(height) || height < 1
            || !Number.isSafeInteger(width * height) || !Array.isArray(runs) || !Array.isArray(geography.seaRegions)) {
            return ['Marine climate requires the canonical macro water mask and sea records.'];
        }
        const used = new Set();
        for (const band of bands) {
            if (!validMarineClimateRecord(band)) return ['Invalid marine climate source.'];
            const s = band.marineSource;
            const sea = geography.seaRegions.find(row => row?.seaRegionId === s.seaRegionId);
            if (sea?.primaryClimateBandId !== band.climateBandId || !Array.isArray(sea.climateBandIds)
                || !sea.climateBandIds.includes(band.climateBandId)
                || used.has(s.seaRegionId)) return ['Marine climate source and sea record disagree.'];
            used.add(s.seaRegionId);
            let land = 0;
            for (const [start, length] of s.cellRuns) {
                const end = start + length;
                if (end > width * height || start % width + length > width) return ['Marine climate source leaves the macro raster.'];
                while (land < runs.length && Array.isArray(runs[land]) && runs[land][0] + runs[land][1] <= start) land += 1;
                if (land < runs.length && (!Array.isArray(runs[land]) || runs[land][0] < end)) {
                    return ['Marine climate source includes land.'];
                }
            }
        }
        return [];
    }

    Object.assign(macro, { measureMarineClimate, validMarineClimateRecord, validateMarineClimateSources });
})();
