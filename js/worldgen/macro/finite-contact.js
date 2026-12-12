(() => {
    const macro = window.Game.systems.worldgenMacro;
    const model = 'finite_shared_face_load_v1';

    // The raster decides which plates touch. Project their unit faces onto
    // the common tangent. Counting staircase edges as length would favour
    // oblique contacts. The nearest-centre partition has convex cells.
    function projectContact(boundary, faces) {
        const [a, b] = boundary.plateIds.map(id => boundary.seedPoints[id]);
        const length = Math.hypot(b.x - a.x, b.y - a.y);
        if (!length || !faces?.length) throw new Error('Missing physical contact geometry.');
        const tx = (a.y - b.y) / length, ty = (b.x - a.x) / length;
        const x = (a.x + b.x) / 2, y = (a.y + b.y) / 2;
        let lo = Infinity, hi = -Infinity;
        for (const face of faces) {
            const t = (face.x - x) * tx + (face.y - y) * ty;
            const half = Math.abs(face.vertical ? ty : tx) / 2;
            lo = Math.min(lo, t - half);
            hi = Math.max(hi, t + half);
        }
        if (!(hi > lo)) throw new Error('Empty physical contact span.');
        return [lo, hi].map(t => ({ x: x + t * tx, y: y + t * ty }));
    }

    // Convolve a finite line load with the existing compact radial kernel
    // (1-r/R)^p. In units of R the integral on an infinite centreline is
    // 2/(p+1). A short contact cannot supply the peak load of a long one.
    function finiteContactWeight(a, b, x, y, radius, power) {
        const length = Math.hypot(b.x - a.x, b.y - a.y);
        if (!length || !(radius > 0) || (power !== 1 && power !== 2)) {
            throw new RangeError('Invalid finite contact kernel.');
        }
        const ux = (b.x - a.x) / length, uy = (b.y - a.y) / length;
        const d = Math.abs((x - a.x) * uy - (y - a.y) * ux) / radius;
        if (d >= 1) return 0;
        const t = ((x - a.x) * ux + (y - a.y) * uy) / radius;
        const reach = Math.sqrt(1 - d * d);
        const lo = Math.max(-reach, -t), hi = Math.min(reach, length / radius - t);
        if (hi <= lo) return 0;
        function primitive(z) {
            const distanceIntegral = d === 0 ? z * Math.abs(z) / 2
                : (z * Math.hypot(z, d) + d * d * Math.asinh(z / d)) / 2;
            return power === 1 ? z - distanceIntegral
                : z - 2 * distanceIntegral + z * (d * d + z * z / 3);
        }
        return Math.max(0, Math.min(1, (primitive(hi) - primitive(lo)) * (power + 1) / 2));
    }

    macro.finiteContact = Object.freeze({ model, projectContact, finiteContactWeight });
})();
