/*
 * Zoom and pan for the family tree view.
 *
 * The pure helpers (clampScale, zoomAt, fitState, transformFor) are tested in
 * budgie_bird/tests/js/familytree_zoom_test.js; init() wires them to the DOM.
 */
(function (root, factory) {
    "use strict";
    var api = factory();
    if (typeof module !== "undefined" && module.exports) {
        module.exports = api;
    } else {
        root.FamilyTreeZoom = api;
    }
})(typeof window !== "undefined" ? window : this, function () {
    "use strict";

    var MIN_SCALE = 0.1;
    var MAX_SCALE = 2;
    var ZOOM_STEP = 1.2;
    var FIT_PADDING = 20;

    function clampScale(scale) {
        return Math.min(MAX_SCALE, Math.max(MIN_SCALE, scale));
    }

    // Zoom by `factor`, keeping viewport point (px, py) in the same place.
    function zoomAt(state, factor, px, py) {
        var scale = clampScale(state.scale * factor);
        var ratio = scale / state.scale;
        return {
            scale: scale,
            x: px - (px - state.x) * ratio,
            y: py - (py - state.y) * ratio,
        };
    }

    // Scale (never above 100%) and centre the content inside the viewport.
    function fitState(contentW, contentH, viewW, viewH) {
        var scale = clampScale(
            Math.min(
                1,
                (viewW - 2 * FIT_PADDING) / contentW,
                (viewH - 2 * FIT_PADDING) / contentH
            )
        );
        return {
            scale: scale,
            x: (viewW - contentW * scale) / 2,
            y: (viewH - contentH * scale) / 2,
        };
    }

    function transformFor(state) {
        return (
            "translate(" + state.x + "px, " + state.y + "px) scale(" + state.scale + ")"
        );
    }

    function init(viewport, content) {}

    return {
        MIN_SCALE: MIN_SCALE,
        MAX_SCALE: MAX_SCALE,
        ZOOM_STEP: ZOOM_STEP,
        FIT_PADDING: FIT_PADDING,
        clampScale: clampScale,
        zoomAt: zoomAt,
        fitState: fitState,
        transformFor: transformFor,
        init: init,
    };
});
