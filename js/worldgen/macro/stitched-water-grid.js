(() => {
    const macro = window.Game.systems.worldgenMacro;

    function createStitchedWaterGrid(mask, { grid, signed }, { routing = true } = {}) {
        const { width, height, threshold, values } = mask;
        const { originX, originY, subdivision, width: fineWidth, height: fineHeight } = grid;
        const offset = values.length;
        const total = offset + signed.length;
        const anchors = new Int32Array(offset);
        const wet = new Uint8Array(total);
        const footprint = new Int32Array(total);
        const macroAnchor = new Int32Array(total).fill(-1);
        for (let cell = 0; cell < offset; cell += 1) {
            const x = (cell % width - originX) * subdivision;
            const y = (Math.floor(cell / width) - originY) * subdivision;
            const covered = x >= 0 && y >= 0 && x < fineWidth && y < fineHeight;
            anchors[cell] = covered ? offset + y * fineWidth + x : cell;
            macroAnchor[anchors[cell]] = cell;
            if (!covered) {
                wet[cell] = Number(values[cell] < threshold);
                footprint[cell] = cell;
            }
        }
        for (let cell = 0; cell < signed.length; cell += 1) {
            wet[offset + cell] = Number(signed[cell] <= 0);
            // A footprint indicates intersection with a coarse outage area.
            // It never serves as a route vertex or determines wetness.
            footprint[offset + cell] = (originY + Math.round(Math.floor(cell / fineWidth) / subdivision)) * width
                + originX + Math.round(cell % fineWidth / subdivision);
        }
        const neighbors = routing ? new Int32Array(total * 4).fill(-1) : null;
        for (let cell = 0; routing && cell < total; cell += 1) {
            const adjacent = [];
            if (cell < offset) {
                if (anchors[cell] !== cell) continue;
                macro.forEachCardinalNeighbor(cell, width, offset, next => adjacent.push(anchors[next]));
            } else {
                const fine = cell - offset;
                macro.forEachCardinalNeighbor(fine, fineWidth, signed.length, next => adjacent.push(offset + next));
                const anchor = macroAnchor[cell];
                const x = fine % fineWidth;
                if (anchor >= 0 && (x === 0 || x === fineWidth - 1 || fine < fineWidth || fine >= signed.length - fineWidth)) {
                    macro.forEachCardinalNeighbor(anchor, width, offset, next => {
                        if (anchors[next] === next) adjacent.push(next);
                    });
                }
            }
            neighbors.set(adjacent, 4 * cell);
        }
        const stepUnits = (a, b) => a >= offset && b >= offset ? 1 : subdivision;
        function point(cell) {
            if (cell < offset) return [cell % width, Math.floor(cell / width)];
            const i = cell - offset;
            return [originX + i % fineWidth / subdivision, originY + Math.floor(i / fineWidth) / subdivision];
        }
        function validVertex(cell) {
            return Number.isSafeInteger(cell) && cell >= 0 && cell < total && (cell >= offset || anchors[cell] === cell);
        }
        function validEdge(a, b) {
            if (!validVertex(a) || !validVertex(b)) return false;
            const [x, y] = point(a), [u, v] = point(b);
            return Math.abs(x - u) + Math.abs(y - v) === stepUnits(a, b) / subdivision;
        }
        const ocean = routing ? new Uint8Array(total) : null;
        if (routing) {
            const queue = new Int32Array(total);
            let end = 0;
            function visit(cell) {
                if (!wet[cell] || ocean[cell]) return;
                ocean[cell] = 1;
                queue[end++] = cell;
            }
            for (let x = 0; x < width; x += 1) {
                visit(anchors[x]);
                visit(anchors[offset - width + x]);
            }
            for (let y = 1; y < height - 1; y += 1) {
                visit(anchors[y * width]);
                visit(anchors[(y + 1) * width - 1]);
            }
            for (let i = 0; i < end; i += 1) {
                for (let n = queue[i] * 4; n < queue[i] * 4 + 4; n += 1) visit(neighbors[n]);
            }
        }
        function isTerminal(cell, blocked, blockedVertices) {
            const node = anchors[cell];
            if (!wet[node] || blocked?.has(cell) || blockedVertices?.has(node)) return false;
            for (let i = 4 * node; i < 4 * node + 4; i += 1) {
                const next = neighbors[i];
                if (wet[next] && !blocked?.has(footprint[next]) && !blockedVertices?.has(next)) return true;
            }
            return false;
        }
        function shoreEdge(land, water) {
            const a = anchors[land], b = anchors[water];
            if (wet[a] || !wet[b]) return undefined;
            const horizontal = Math.floor(land / width) === Math.floor(water / width);
            if (Math.abs(land - water) !== (horizontal ? 1 : width)) return undefined;
            if (a < offset || b < offset) return validEdge(a, b) ? [a, b] : undefined;
            const step = (b > a ? 1 : -1) * (horizontal ? 1 : fineWidth);
            let shore;
            for (let i = a + step; i !== b + step; i += step) {
                if (shore && !wet[i]) return undefined;
                if (!shore && wet[i]) shore = [i - step, i];
            }
            return shore;
        }
        function trace(from, targets, blocked, blockedVertices) {
            const distance = new Int32Array(total).fill(-1);
            const previous = new Int32Array(total).fill(-1);
            const source = anchors[from];
            if (!wet[source] || blocked?.has(from) || blockedVertices?.has(source)) return { distance, previous };
            const pending = new Set(targets.map(cell => anchors[cell]));
            const buckets = [[source]];
            distance[source] = 0;
            for (let units = 0; units < buckets.length; units += 1) {
                for (const cell of buckets[units] ?? []) {
                    if (distance[cell] !== units) continue;
                    pending.delete(cell);
                    if (!pending.size) return { distance, previous };
                    for (let i = cell * 4; i < cell * 4 + 4; i += 1) {
                        const next = neighbors[i];
                        if (!wet[next] || blocked?.has(footprint[next]) || blockedVertices?.has(next)) continue;
                        const cost = units + stepUnits(cell, next);
                        if (distance[next] >= 0 && distance[next] <= cost) continue;
                        distance[next] = cost;
                        previous[next] = cell;
                        (buckets[cost] ??= []).push(next);
                    }
                }
                buckets[units] = undefined;
            }
            return { distance, previous };
        }
        function readPath(search, from, to) {
            const start = anchors[from], end = anchors[to];
            if (search.distance[end] < 0) return undefined;
            const path = [];
            for (let cell = end; cell !== start; cell = search.previous[cell]) path.push(cell);
            path.push(start);
            return path.reverse();
        }
        return { grid, offset, anchors, point, wet, footprint, validVertex, validEdge, stepUnits, isTerminal, shoreEdge, trace, readPath,
            isOcean: cell => ocean[anchors[cell]] === 1,
            travel: path => path.slice(1).reduce((sum, cell, index) => sum + stepUnits(path[index], cell), 0) / subdivision };
    }

    macro.createStitchedWaterGrid = createStitchedWaterGrid;
})();
