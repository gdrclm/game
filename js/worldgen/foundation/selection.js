(() => {
    const systems = window.Game.systems;
    const admission = systems.worldgenAdmission;
    const retry = systems.worldgenRetry;
    const algorithm = 'uint32-weyl-9e3779b9-v1';
    const domain = 2 ** 32;
    const candidate = (seed, i) => (seed + Math.imul(i, 0x9e3779b9)) >>> 0;
    const freeze = value => {
        if (value && typeof value === 'object' && !Object.isFrozen(value)) {
            for (const entry of Object.values(value)) freeze(entry);
            Object.freeze(value);
        }
        return value;
    };

    // The test harness uses a small finite permutation. Production always
    // binds the whole domain, never a caller-provided attempt limit.
    function createSelector(assess, versions, size = domain, next = candidate) {
        return async function selectWorld(requestedSeed, { resume, signal, onAttempt,
            generationVersion = resume === undefined ? systems.worldgenFoundation.defaultGenerationVersion : undefined,
            admissionVersion = admission.version, retryPolicy = retry.version } = {}) {
            // New-world defaults must never reinterpret a checkpoint.
            if (resume !== undefined && generationVersion === undefined) {
                throw new RangeError('Selection checkpoint requires an explicit generation version.');
            }
            admission.assertVersion(admissionVersion);
            if (retryPolicy !== retry.version) throw new RangeError('Unsupported selection retry policy.');
            if (!Number.isInteger(requestedSeed) || requestedSeed < 0 || requestedSeed >= size
                || !Object.values(versions).includes(generationVersion)) throw new RangeError('Invalid seed or generation version.');
            const streams = generationVersion === versions.causal ? systems.worldgenPhase0.causalStreams : null;
            const identity = { retryPolicy, algorithm, admissionVersion, generationVersion, requestedSeed,
                ...(streams && { streamVersion: streams.version }) };
            // Pages also represent the last uint32 attempt (2^32 is not an array length).
            const history = [];
            let cursor = 0;
            function append(row) {
                if (cursor % 256 === 0) history.push([]);
                history.at(-1).push(freeze(row));
                cursor++;
            }
            if (resume !== undefined) {
                const invalid = () => { throw new RangeError('Invalid or incompatible selection checkpoint.'); };
                if (resume?.status !== 'cancelled' || !Array.isArray(resume.history)
                    || resume.streamVersion !== identity.streamVersion
                    || Object.entries(identity).some(([key, value]) => resume[key] !== value)) invalid();
                for (const page of resume.history) {
                    if (!Array.isArray(page) || !page.length || page.length > 256) invalid();
                    for (const row of page) {
                        if (row?.seed !== next(requestedSeed, cursor) || row.generationVersion !== generationVersion
                            || row.streamVersion !== identity.streamVersion
                            || (streams && row.admission?.macroSeed !== streams.derive(row.seed).macroGeographySeed)
                            || row.admission?.version !== admissionVersion || !retry.canRetry(row)) invalid();
                        append(structuredClone(row));
                    }
                }
                if (cursor !== resume.cursor || cursor >= size) invalid();
            }
            function finish(status, world = null) {
                return Object.freeze({ ...identity, status, cursor, history: freeze(history),
                    effectiveSeed: world ? next(requestedSeed, cursor - 1) : null, world });
            }
            while (cursor < size) {
                if (signal?.aborted) return finish('cancelled');
                const seed = next(requestedSeed, cursor);
                const { attempt, world } = assess(seed, { generationVersion, admissionVersion });
                if (attempt.admission && attempt.admission.version !== admissionVersion) throw new RangeError('Admission version mismatch.');
                append(attempt);
                if (onAttempt) await onAttempt(attempt, cursor);
                if (attempt.status === 'accepted') return finish('accepted', world);
                if (!retry.canRetry(attempt)) return finish('stopped');
                // A synchronous Phase 0–2 replay is atomic. Let the browser process cancellation.
                if (cursor < size && !signal?.aborted) await new Promise(resolve => setTimeout(resolve, 0));
            }
            return finish('exhausted');
        };
    }

    systems.worldgenSelection = Object.freeze({ createSelector, candidate, freeze });
})();
