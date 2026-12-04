(() => {
    const macro = window.Game.systems.worldgenMacro;

    function measureRegionalWaterProjection(surface, macroWidth) {
        const { grid, signed } = surface;
        const { width, height, subdivision, originX, originY } = grid;
        const blocked = new Set();
        const closedLandfalls = new Set();
        const open = macro.indexRegionalOpenWater(surface);
        let detourCount = 0;

        function crossesWater(x, y, dx, dy) {
            const step = dx + dy * width;
            const start = y * width + x;
            const end = start + step * subdivision;
            if (signed[start] > 0 || signed[end] > 0) return true;

            let straight = true;
            for (let distance = 1; distance < subdivision; distance += 1) {
                if (signed[start + step * distance] > 0) {
                    straight = false;
                    break;
                }
            }
            if (straight) return true;

            // Search the two incident macro cells on either side of the
            // shared edge. Both endpoints and the full bypass must be wet.
            const radius = subdivision;
            const left = Math.max(0, x - dy * radius);
            const right = Math.min(width - 1, x + dx * subdivision + dy * radius);
            const top = Math.max(0, y - dx * radius);
            const bottom = Math.min(height - 1, y + dy * subdivision + dx * radius);
            const visited = new Set([start]);
            for (const cell of visited) {
                if (cell === end) {
                    detourCount += 1;
                    return true;
                }
                macro.forEachCardinalNeighbor(cell, width, signed.length, next => {
                    const nx = next % width;
                    const ny = Math.floor(next / width);
                    if (nx >= left && nx <= right && ny >= top && ny <= bottom && signed[next] <= 0) visited.add(next);
                });
            }
            return false;
        }

        for (let y = 0; y < height; y += subdivision) {
            for (let x = 0; x < width; x += subdivision) {
                const cell = (originY + y / subdivision) * macroWidth + originX + x / subdivision;
                if (signed[y * width + x] <= 0 && !open[y * width + x]) closedLandfalls.add(cell);
                if (x + subdivision < width && !crossesWater(x, y, 1, 0)) blocked.add(cell * 2);
                if (y + subdivision < height && !crossesWater(x, y, 0, 1)) blocked.add(cell * 2 + 1);
            }
        }
        return { blocked, closedLandfalls, detourCount, macroWidth };
    }

    function allowsRegionalWaterStep(projection, a, b) {
        if (!projection?.blocked.size) return true;
        return !projection.blocked.has(Math.min(a, b) * 2 + Number(Math.abs(a - b) === projection.macroWidth));
    }

    Object.assign(macro, { measureRegionalWaterProjection, allowsRegionalWaterStep });
})();
