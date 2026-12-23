/* Loaded temporarily by KWin only during recording. */
var rooznegarHeartbeat = (function () {
    var modern = typeof workspace.windowActivated !== "undefined";
    var previous = null;
    function current() {
        return modern ? workspace.activeWindow : workspace.activeClient;
    }
    function report() {
        var w = current();
        var valid = w && !w.desktopWindow && !w.dock && !w.lockScreen;
        callDBus("__DESTINATION__", "/Journal", "local.rooznegar.Journal", "Focus",
                 valid ? String(w.resourceClass || w.desktopFileName || w.resourceName || "") : "",
                 valid ? String(w.caption || "") : "");
    }
    function activate() {
        if (previous) {
            try { previous.captionChanged.disconnect(report); } catch (e) {}
        }
        previous = current();
        if (previous && previous.captionChanged)
            previous.captionChanged.connect(report);
        report();
    }
    if (modern) workspace.windowActivated.connect(activate);
    else workspace.clientActivated.connect(activate);
    var timer = new QTimer();
    timer.interval = 1000;
    timer.timeout.connect(report);
    timer.start();
    activate();
    // Retain the timer and the callbacks throughout the script's lifetime.
    return timer;
})();
