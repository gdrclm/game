(() => {
    const phase0 = window.Game.systems.worldgenPhase0;
    const version = 'phase0-streams-v1';
    const registry = phase0.getPhaseSubSeedNamespaceRegistry();

    // Only the root and a stable stream address enter either path. Phase numbers
    // determine reservation order, never the number of draws made by a consumer.
    function resolve(root, { namespaceId, contractKey }, reserved) {
        const address = `root:${root}|version:${version}|namespace:${namespaceId}|contractKey:${contractKey}`;
        for (let i = 0; i <= registry.length; i++) {
            const key = i ? `${address}|collisionIndex:${i}` : address;
            let hash = 2166136261;
            for (let j = 0; j < key.length; j++) hash = Math.imul(hash ^ key.charCodeAt(j), 16777619);
            if (!reserved.has(hash >>> 0)) return hash >>> 0;
        }
        throw new Error('Unable to derive a distinct Phase 0 stream.');
    }

    function derive(root) {
        if (!Number.isInteger(root) || root < 0 || root > 0xffffffff) throw new RangeError('Expected uint32 root.');
        const used = new Set();
        const seeds = {};
        for (const entry of registry) {
            const seed = resolve(root, entry, used);
            used.add(seed);
            seeds[entry.contractKey] = seed;
        }
        phase0.assertWorldSubSeedMap(seeds);
        return Object.freeze(seeds);
    }

    phase0.causalStreams = Object.freeze({ version, derive, resolve });
})();
