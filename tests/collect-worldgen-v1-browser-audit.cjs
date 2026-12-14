#!/usr/bin/env node
'use strict';

const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const { chromium } = require('playwright');
const { foundationBrowserScripts } = require('../js/worldgen/foundation/node.cjs');

const [baseUrl, executablePath] = process.argv.slice(2);
assert(baseUrl, 'Usage: node tests/collect-worldgen-v1-browser-audit.cjs BASE_URL [CHROMIUM_PATH]');

async function run() {
    const revision = execFileSync('git', ['rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
    const browser = await chromium.launch({ executablePath, headless: true });
    const output = { revision, node: process.version, chromium: browser.version(), tests: [] };
    try {
        for (const [path, expected] of [['tests/worldgen-phase0-tests.html', 5], ['tests/crafting-tests.html', 270]]) {
            const page = await browser.newPage();
            const pageErrors = [];
            page.on('pageerror', error => pageErrors.push(error.message));
            const response = await page.goto(new URL(path, baseUrl).href);
            assert.equal(response.status(), 200);
            await page.waitForFunction(() => /Провалено: \d+/.test(document.querySelector('#summary')?.textContent ?? ''));
            const summary = await page.locator('#summary').textContent();
            const [total, passed, failed] = summary.match(/\d+/g).map(Number);
            assert.deepEqual([total, passed, failed], [expected, expected, 0]);
            assert.equal(await page.locator('.test.fail').count(), 0);
            assert.deepEqual(pageErrors, []);
            output.tests.push({ path, total, passed, failed, pageErrors });
            await page.close();
        }
        const page = await browser.newPage();
        const pageErrors = [];
        page.on('pageerror', error => pageErrors.push(error.message));
        const response = await page.goto(baseUrl, { waitUntil: 'networkidle' });
        assert.equal(response.status(), 200);
        const canvases = await page.locator('canvas').evaluateAll(nodes => nodes.map(node => node.id));
        assert.deepEqual(canvases, ['mapCanvas', 'gameCanvas', 'selectedCharacterPortrait']);
        assert(await page.evaluate(() => typeof window.Game?.systems?.worldgenPhase0?.createPhase0OrchestrationAdapter === 'function'));
        assert.deepEqual(pageErrors, []);
        output.gameBoot = { status: response.status(), canvases, pageErrors };
        for (const file of foundationBrowserScripts) {
            await page.addScriptTag({ url: new URL(file, baseUrl).href });
        }
        const foundation = await page.evaluate(async () => {
            const { runWorldGenFoundation, generationVersions, defaultGenerationVersion } = window.Game.systems.worldgenFoundation;
            const storage = () => JSON.stringify([localStorage, sessionStorage]);
            const initialStorage = storage();
            const legacy = { generationVersion: generationVersions.legacy };
            const c3 = { generationVersion: generationVersions.independent };
            const current = runWorldGenFoundation(2027808484);
            const creation = [current.generationVersion, current.phase0.streamVersion];
            const measure = ({ generationVersion, phase1 }) => ({
                generationVersion, continents: phase1.macroGeographyPackage.continents.length
            });
            const historical = measure(runWorldGenFoundation(3224355349, legacy));
            const positive = measure(runWorldGenFoundation(1168653571, c3));
            const projected = measure(runWorldGenFoundation(2269445513, c3));
            const polar = runWorldGenFoundation(2165272924, legacy).phase1.macroGeographyPackage;
            const band = polar.climateBands.find(row => row.climateBandId === 'climate_marine_sea_04');
            const polarSource = [band.marineSource.cellCount, polar.environmentalCoverage.climateBands[band.climateBandId].landCellCount];
            const stitched = runWorldGenFoundation(3073967311, legacy).phase1.macroGeographyPackage;
            const macroCells = stitched.worldBounds.width * stitched.worldBounds.height;
            const stitchedPaths = { version: stitched.marineGeometryVersion, routes: stitched.marineRouteGeometry.length,
                crossesResolutions: stitched.marineRouteGeometry.some(route => route.legs.some(leg =>
                    leg.vertices.some(cell => cell < macroCells) && leg.vertices.some(cell => cell >= macroCells))) };
            let negative;
            let invalidVersionRejected;
            try {
                runWorldGenFoundation(3224355349, c3);
            } catch (error) {
                const report = error.evidence.phase1Report;
                negative = { phase: error.phase, generationVersion: error.generationVersion,
                    score: report.scores.chokeValue, reasons: report.failReasons,
                    passages: error.evidence.geographyAdmission.measuredMaritimeChokepointIds.length };
            }
            try {
                runWorldGenFoundation(3224355349, { generationVersion: 'unregistered' });
            } catch (error) {
                invalidVersionRejected = error instanceof RangeError;
            }
            const { selectWorld } = window.Game.systems.worldgenFoundation;
            const controller = new AbortController();
            const paused = await selectWorld(0, { ...c3, signal: controller.signal, onAttempt: () => controller.abort() });
            const cancelGameplay = new AbortController();
            const checkpoint = await selectWorld(3224355349, { ...c3, signal: cancelGameplay.signal,
                onAttempt: () => cancelGameplay.abort() });
            const resumed = await selectWorld(checkpoint.requestedSeed, { ...c3, signal: cancelGameplay.signal,
                resume: JSON.parse(JSON.stringify(checkpoint)) });
            const policyCheck = [checkpoint.status, resumed.cursor, resumed.retryPolicy, resumed.history[0][0].status,
                resumed.history[0][0].decision.predicates[0].actual];
            const selected = await selectWorld(1168653571, { ...c3, onAttempt: row => {
                if (row.status !== 'accepted') throw new Error('Expected C3 positive.');
            } });
            const selection = [paused.status, paused.cursor, paused.history[0][0].status,
                selected.status, selected.effectiveSeed, selected.world.admission.connected];
            const experiment = runWorldGenFoundation(1168653571, {
                generationVersion: generationVersions.mainlandExperiment, includeAdmission: true
            });
            const mainland = [experiment.generationVersion, experiment.admission.connected,
                experiment.phase1.macroGeographyPackage.plateContactProvenance.comparison.deformation];
            return { mainland, creation, defaultGenerationVersion, historical, positive, projected, polarSource, stitchedPaths, selection,
                negative, policyCheck, invalidVersionRejected, storageUnchanged: initialStorage === storage() };
        });
        assert.deepEqual(foundation.mainland, ['worldgen-v1-06a-finite-contact', 86, 'finite_shared_face_load_v1']);
        assert.deepEqual(foundation.selection, ['cancelled', 1, 'geographic', 'accepted', 1168653571, 40]);
        assert.deepEqual(foundation.policyCheck, ['cancelled', 1, 'measured-suitability-v1', 'retryable_gameplay',
            0.28812853676745054]);
        assert.equal(foundation.defaultGenerationVersion, 'worldgen-v1-causal-streams');
        assert.deepEqual(foundation.creation, [foundation.defaultGenerationVersion, 'phase0-streams-v1']);
        assert.deepEqual(foundation.historical, { generationVersion: 'worldgen-v1-legacy', continents: 2 });
        assert.deepEqual(foundation.positive, { generationVersion: 'worldgen-v1-c3', continents: 2 });
        assert.deepEqual(foundation.projected, foundation.positive);
        assert.deepEqual(foundation.polarSource, [71, 0]);
        assert.deepEqual(foundation.stitchedPaths, { version: 2, routes: 6, crossesResolutions: true });
        assert.deepEqual(foundation.negative, { phase: 'phase1', generationVersion: 'worldgen-v1-c3', score: 0.2881,
            reasons: ['choke usefulness score 0.29 is below the minimum threshold.'], passages: 1 });
        assert(foundation.invalidVersionRejected && foundation.storageUnchanged);
        assert.deepEqual(pageErrors, []);
        output.foundation = foundation;
        console.log(JSON.stringify(output, null, 2));
    } finally {
        await browser.close();
    }
}

run().catch(error => {
    console.error(error);
    process.exitCode = 1;
});
