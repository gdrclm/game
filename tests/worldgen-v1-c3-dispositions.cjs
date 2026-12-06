'use strict';

const assert = require('node:assert/strict');
const evidence = require('../docs/context/review/f8t/closure/independent-datum/independent-geology-water-verification.json');
const prior = require('../docs/context/review/f8t/closure/independent-datum/independent-geology-water-follow-up.json');

const mandatory = new Set(evidence.mandatorySeeds.map(Number).concat([
    1665754063, 2666689910, 1240171611, 4286438917, 4144686569, 1683167796,
    2248663653, 1122193213, 3479992453, 3418526133, 813476365, 3224355349
]));

function assertC3MandatoryOutcome(row) {
    if (row.seed === 358850513) {
        const { model, hashes } = row.observation;
        assert(row.deterministic);
        assert.equal(row.exported, false);
        assert.equal(row.phase, 'phase1');
        assert.match(row.reason, /"continents" must contain at least 2 item/);
        assert.deepEqual(model.preMarineContinentAreas, [7732, 826]);
        assert.deepEqual(model.continentalTopologyTransition.projectedAreas, [7728]);
        assert.deepEqual(model.finalContinentAreas, [7728]);
        assert.equal(hashes.final, '33fd1a2678ff5f5de6b0b271a9d4b28684dec4592bdba2ca74955ec572e8f0fd');
        assert.equal(hashes.regional, 'a942f8f3e39b5b105371a6320a41b5094e2e0fa7b1dadede88dee9959f43d65b');
        return;
    }
    if (!mandatory.has(row.seed)) return;
    const earlier = prior.knownCases[row.seed];
    const model = row.observation.model;
    assert(row.deterministic, `Required world ${row.seed} must reproduce.`);
    if (row.seed === 2269445513) {
        assert.equal(row.exported, true);
        assert(model.continentalSupport);
        assert.deepEqual(model.preMarineContinentAreas, [4393]);
        assert.deepEqual(model.continentalTopologyTransition.projectedAreas, [2482, 1899]);
        assert.deepEqual(model.finalContinentAreas, [2482, 1899]);
        return;
    }
    assert.equal(row.exported, earlier.exported, `Changed required C3 result on ${row.seed}.`);
    if (row.exported) return;

    assert.equal(row.phase, 'phase1');
    assert.equal(row.reason, earlier.reason);
    if (row.seed === 3224355349) {
        assert.equal(row.observation.phase1Scores.chokeValue, 0.2881);
        assert.deepEqual(row.phase1Reasons, ['choke usefulness score 0.29 is below the minimum threshold.']);
        assert.deepEqual(row.geographyAdmission.missingRequirements, []);
        assert(model.continentalSupport && model.islandCapacity === 44);
        return;
    }
    if (row.reason.includes('"continents"')) {
        assert(model.finalContinentAreas.length < 2,
            `Expected measured final continental ineligibility on ${row.seed}.`);
    }
    if (row.reason.includes('"archipelagoRegions"')) {
        assert.equal(model.archipelagoRecords, 0);
        assert(model.physicalIslandParents < 2,
            `Expected insufficient physical archipelago carriers on ${row.seed}.`);
    }
    if (row.reason.includes('"chokepoints"')) {
        assert.deepEqual(row.geographyAdmission.measuredMaritimeChokepointIds, []);
    }
    assert(/"(continents|archipelagoRegions)"/.test(row.reason),
        `Unclassified mandatory export failure on ${row.seed}.`);
}

module.exports = { assertC3MandatoryOutcome };
