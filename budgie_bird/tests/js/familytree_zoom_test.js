/* Run with: node budgie_bird/tests/js/familytree_zoom_test.js */
"use strict";

const assert = require("assert");
const zoom = require("../../static/js/familytree_zoom.js");

// clampScale keeps the zoom between 10% and 200%
assert.strictEqual(zoom.clampScale(0.01), 0.1);
assert.strictEqual(zoom.clampScale(5), 2);
assert.strictEqual(zoom.clampScale(0.5), 0.5);

// zoomAt keeps the point under the cursor in place
assert.deepStrictEqual(zoom.zoomAt({ scale: 1, x: 0, y: 0 }, 2, 100, 50), {
    scale: 2,
    x: -100,
    y: -50,
});

// zoomAt stops at the upper limit
assert.strictEqual(zoom.zoomAt({ scale: 2, x: 0, y: 0 }, 2, 0, 0).scale, 2);

// zoomAt stops at the lower limit without shifting the tree
assert.deepStrictEqual(zoom.zoomAt({ scale: 0.1, x: 10, y: 10 }, 0.5, 0, 0), {
    scale: 0.1,
    x: 10,
    y: 10,
});

// fitState never enlarges a small tree beyond 100% and centres it
assert.deepStrictEqual(zoom.fitState(200, 100, 1000, 800), {
    scale: 1,
    x: 400,
    y: 350,
});

// fitState shrinks a large tree to fit inside the padding
const fitted = zoom.fitState(2000, 1000, 1040, 540);
assert.strictEqual(fitted.scale, 0.5);
assert.strictEqual(fitted.x, 20);
assert.strictEqual(fitted.y, 20);

// fitState does not go below the minimum zoom
assert.strictEqual(zoom.fitState(100000, 100, 1000, 800).scale, 0.1);

// transformFor builds the CSS transform
assert.strictEqual(
    zoom.transformFor({ scale: 0.5, x: 20, y: -3 }),
    "translate(20px, -3px) scale(0.5)"
);

// wheelFactor: mouse wheel (pixels) zooms gently
assert.strictEqual(zoom.wheelFactor({ deltaY: -100, deltaMode: 0, ctrlKey: false }), Math.exp(0.2));

// wheelFactor: trackpad pinch (ctrlKey, small deltas) zooms faster
assert.strictEqual(zoom.wheelFactor({ deltaY: -10, deltaMode: 0, ctrlKey: true }), Math.exp(0.1));

// wheelFactor: line-based wheels (deltaMode 1) count 16px per line
assert.strictEqual(zoom.wheelFactor({ deltaY: 3, deltaMode: 1, ctrlKey: false }), Math.exp(-3 * 16 * 0.002));

console.log("familytree_zoom: all tests passed");
