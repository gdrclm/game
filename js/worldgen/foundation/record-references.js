(() => {
    const macro = window.Game.systems.worldgenMacro;
    // The same owner validates the source package and the Phase 2 projection.
    function assertFoundationRecordReferences(geography) {
        const errors = macro.validateMacroRecordCollections(geography, true)
            .map(({ collection, index, message }) => `${collection}${index === undefined ? '' : '[' + index + ']'} ${message}`);
        if (errors.length) {
            const error = new Error(errors.slice(0, 12).join(' '));
            error.issues = errors;
            throw error;
        }
    }

    macro.assertFoundationRecordReferences = assertFoundationRecordReferences;
})();
