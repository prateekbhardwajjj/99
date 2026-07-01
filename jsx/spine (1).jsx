// A log report to be displayed at the end of the script execution.
var logReport = "=== Spine Resize Log ===\nStarted: " + new Date().toString() + "\n\n";
 
/**
* Appends a message to the global log report.
* @param {string} msg The message to log.
*/
function log(msg) {
    logReport += msg + "\n";
}
 
// --- Configuration ---
// *** NEW: Enter your desired spine width in Millimeters and the document's DPI here. ***
var SPINE_WIDTH_MM = 22.80; // The physical width you want for the spine.
var DOCUMENT_DPI = 300; // Check your document's DPI (Image > Image Size...). 300 is common for print.
 
/**
* Safely gets the bounding box of a layer in PIXELS.
* This function assumes the document's ruler units are already set to pixels.
* @param {Layer} layer The Photoshop layer object.
* @returns {object|null} An object with width, height, left, and right properties in pixels, or null if invalid.
*/
function getBoundsSafe(layer) {
    try {
        if (!layer.visible || !layer.bounds || layer.bounds.length !== 4) {
            return null;
        }
        return {
            width: layer.bounds[2].value - layer.bounds[0].value,
            height: layer.bounds[3].value - layer.bounds[1].value,
            left: layer.bounds[0].value,
            right: layer.bounds[2].value
        };
    } catch (e) {
        log("Error getting bounds for layer " + layer.name + ": " + e);
        return null;
    }
}
 
/**
* Collects all top-level layer groups (LayerSets) from the document.
* @param {Document} doc The active Photoshop document.
* @returns {Array<LayerSet>} An array of top-level group layers.
*/
function collectTopGroups(doc) {
    var topGroups = [];
    for (var i = 0; i < doc.layers.length; i++) {
        var layer = doc.layers[i];
        if (layer.typename === "LayerSet") {
            topGroups.push(layer);
        }
    }
    return topGroups;
}
 
/**
* Detects the spine group based on the heuristic that it is the narrowest group.
* @param {Array<LayerSet>} groups An array of layer groups to search through.
* @returns {LayerSet|null} The detected spine layer group, or null if none is found.
*/
function detectSpineGroup(groups) {
    var spine = null;
    var minWidth = Infinity;
 
    for (var i = 0; i < groups.length; i++) {
        var group = groups[i];
        var size = getBoundsSafe(group);
 
        if (!size) {
            log("⚠️ Skipped group (invalid bounds): " + group.name);
            continue;
        }
 
        log("→ Checking Group: " + group.name + " | Width: " + size.width.toFixed(2) + "px");
 
        if (size.width < minWidth) {
            spine = group;
            minWidth = size.width;
        }
    }
 
    if (spine) {
        log("✓ Selected SPINE group: " + spine.name + " | Width = " + minWidth.toFixed(2) + "px");
    } else {
        log("❌ No spine group found.");
    }
 
    return spine;
}
 
/**
* Resizes the detected spine, shifts layers, and expands the canvas.
* @param {Document} doc The active Photoshop document.
* @param {number} newSpineWidthPx The target width for the spine in pixels.
*/
function resizeSpineAndShift(doc, newSpineWidthPx) {
    var topGroups = collectTopGroups(doc);
    log("Top-level groups found: " + topGroups.length);
 
    var spine = detectSpineGroup(topGroups);
    if (!spine) {
        log("Aborting: Spine group could not be identified.");
        return;
    }
 
    var bounds = getBoundsSafe(spine);
    if (!bounds) {
        log("❌ ERROR: Could not get bounds for the selected spine group. Aborting.");
        return;
    }
 
    var deltaWidth = newSpineWidthPx - bounds.width;
    if (Math.abs(deltaWidth) < 1) { // Tolerance of 1 pixel
        log("✓ Spine is already at the correct width. No changes needed.");
        return;
    }
 
    var scaleX = (newSpineWidthPx / bounds.width) * 100;
 
    spine.resize(scaleX, 100, AnchorPosition.TOPLEFT);
    log("✓ Resized spine: original width = " + bounds.width.toFixed(2) + "px, new = " + newSpineWidthPx.toFixed(2) + "px");
 
    for (var i = 0; i < doc.layers.length; i++) {
        var layer = doc.layers[i];
        if (layer === spine || layer.isBackgroundLayer) continue;
 
        var lb = getBoundsSafe(layer);
        if (!lb) continue;
 
        if (lb.left >= bounds.right) {
            layer.translate(deltaWidth, 0);
            log("→ Shifted layer: " + layer.name + " by " + deltaWidth.toFixed(2) + "px");
        }
    }
 
    var currentCanvasWidth = doc.width.value;
    var newCanvasWidth = currentCanvasWidth + deltaWidth;
    doc.resizeCanvas(newCanvasWidth, doc.height, AnchorPosition.TOPLEFT);
    log("✓ Resized canvas to " + newCanvasWidth.toFixed(2) + "px wide.");
}
 
/**
* Main function to run the batch processing script.
*/
function main() {
    if (app.documents.length === 0) {
        alert("Please open a document first to run this script.");
        return;
    }
 
    // *** FIX: Convert desired MM width to Pixels ***
    var newSpineWidthInPixels = (SPINE_WIDTH_MM / 25.4) * DOCUMENT_DPI;
    log("Target spine width: " + SPINE_WIDTH_MM + "mm = " + newSpineWidthInPixels.toFixed(2) + " pixels at " + DOCUMENT_DPI + " DPI.");
 
    var scriptFolder = new File($.fileName).parent;
    var psdFiles = scriptFolder.getFiles("*.psd");
 
    if (psdFiles.length === 0) {
        alert("No PSD files found in the script's folder: " + scriptFolder.fsName);
        return;
    }
 
    var outputFolder = new Folder(scriptFolder.fsName + "/output");
    if (!outputFolder.exists) outputFolder.create();
 
    for (var i = 0; i < psdFiles.length; i++) {
        var currentFile = psdFiles[i];
        if (currentFile.parent.name === "output") continue;
 
        try {
            var doc = open(currentFile);
            log("\n=== Processing: " + doc.name + " ===");
 
            // *** FIX: Force pixel units for calculations and restore original setting after. ***
            var originalRulerUnits = app.preferences.rulerUnits;
            app.preferences.rulerUnits = Units.PIXELS;
 
            resizeSpineAndShift(doc, newSpineWidthInPixels);
 
            app.preferences.rulerUnits = originalRulerUnits; // Restore user's setting
            // *** End of fix ***
 
            var saveFile = new File(outputFolder.fsName + "/" + doc.name);
            doc.saveAs(saveFile);
            doc.close(SaveOptions.DONOTSAVECHANGES);
 
            log("✓ Saved to output: " + saveFile.name);
        } catch (e) {
            log("❌ Failed to process " + currentFile.name + ": " + e.toString());
            if (app.documents.length > 0 && app.activeDocument.name === currentFile.name) {
                app.activeDocument.close(SaveOptions.DONOTSAVECHANGES);
            }
        }
    }
 
    alert(logReport);
}
 
// Run the main function.
main();
 
 