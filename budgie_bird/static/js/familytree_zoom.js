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

    // Zoom factor for a wheel event. Trackpad pinch arrives as ctrlKey wheel
    // events with small deltas, so it gets a larger multiplier.
    function wheelFactor(event) {
        var pixels = event.deltaY * (event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? 800 : 1);
        return Math.exp(-pixels * (event.ctrlKey ? 0.01 : 0.002));
    }

    function transformFor(state) {
        return (
            "translate(" + state.x + "px, " + state.y + "px) scale(" + state.scale + ")"
        );
    }

    function init(viewport, content) {
        var state = { scale: 1, x: 0, y: 0 };
        var pointers = {}; // pointerId -> {x, y} in viewport coordinates

        content.style.transformOrigin = "0 0";

        function apply(next) {
            state = next;
            content.style.transform = transformFor(state);
        }

        function localPoint(event) {
            var rect = viewport.getBoundingClientRect();
            return { x: event.clientX - rect.left, y: event.clientY - rect.top };
        }

        function zoomAroundCentre(factor) {
            apply(zoomAt(state, factor, viewport.clientWidth / 2, viewport.clientHeight / 2));
        }

        function activePointers() {
            return Object.keys(pointers).map(function (id) {
                return pointers[id];
            });
        }

        viewport.addEventListener(
            "wheel",
            function (event) {
                // Not cancelable: the browser already latched this scroll gesture
                // to the page (the frame slid under the cursor), so don't zoom.
                if (!event.cancelable) {
                    return;
                }
                event.preventDefault();
                var point = localPoint(event);
                apply(zoomAt(state, wheelFactor(event), point.x, point.y));
            },
            { passive: false }
        );

        viewport.addEventListener("pointerdown", function (event) {
            // Only the primary button (left mouse, touch, pen) pans
            if (event.button !== 0 || event.target.closest(".family-tree-toolbar")) {
                return;
            }
            viewport.setPointerCapture(event.pointerId);
            pointers[event.pointerId] = localPoint(event);
            viewport.classList.add("is-dragging");
        });

        viewport.addEventListener("pointermove", function (event) {
            var previous = pointers[event.pointerId];
            if (!previous) {
                return;
            }
            var current = localPoint(event);
            var others = activePointers().filter(function (p) {
                return p !== previous;
            });

            if (others.length === 0) {
                // One pointer: drag the tree
                apply({
                    scale: state.scale,
                    x: state.x + current.x - previous.x,
                    y: state.y + current.y - previous.y,
                });
            } else {
                // Two pointers: pinch around the midpoint between them
                var other = others[0];
                var before = Math.hypot(previous.x - other.x, previous.y - other.y);
                var after = Math.hypot(current.x - other.x, current.y - other.y);
                if (before > 0) {
                    apply(
                        zoomAt(
                            state,
                            after / before,
                            (current.x + other.x) / 2,
                            (current.y + other.y) / 2
                        )
                    );
                }
            }
            pointers[event.pointerId] = current;
        });

        function endPointer(event) {
            delete pointers[event.pointerId];
            if (activePointers().length === 0) {
                viewport.classList.remove("is-dragging");
            }
        }
        viewport.addEventListener("pointerup", endPointer);
        viewport.addEventListener("pointercancel", endPointer);
        viewport.addEventListener("lostpointercapture", endPointer);

        // Stop the browser's native image drag so grabbing a bird photo pans
        viewport.addEventListener("dragstart", function (event) {
            event.preventDefault();
        });

        return {
            zoomIn: function () {
                zoomAroundCentre(ZOOM_STEP);
            },
            zoomOut: function () {
                zoomAroundCentre(1 / ZOOM_STEP);
            },
            fit: function () {
                apply(
                    fitState(
                        content.scrollWidth,
                        content.scrollHeight,
                        viewport.clientWidth,
                        viewport.clientHeight
                    )
                );
            },
            reset: function () {
                zoomAroundCentre(1 / state.scale);
            },
            withTransformCleared: function (fn) {
                var saved = content.style.transform;
                content.style.transform = "";
                return Promise.resolve()
                    .then(fn)
                    .finally(function () {
                        content.style.transform = saved;
                    });
            },
        };
    }

    return {
        MIN_SCALE: MIN_SCALE,
        MAX_SCALE: MAX_SCALE,
        ZOOM_STEP: ZOOM_STEP,
        FIT_PADDING: FIT_PADDING,
        clampScale: clampScale,
        zoomAt: zoomAt,
        fitState: fitState,
        transformFor: transformFor,
        wheelFactor: wheelFactor,
        init: init,
    };
});
