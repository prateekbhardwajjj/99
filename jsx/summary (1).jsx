var CONFIG = {
    OUTPUT_FOLDER_NAME: "output",
    LOG_FILE_NAME: "processing_log.txt",

    // Heuristics for identifying elements by their properties
    BACKPAGE_MIN_WIDTH: 1000,
    BACKPAGE_MIN_HEIGHT: 2000,
    BACKPAGE_MAX_X_POS: 20,      // Must be near the left edge
    TITLE_ZONE_PERCENT: 0.30,    // Defines the "title area" as the top 30% of the back page
    BANNER_ZONE_PERCENT: 0.30,   // Defines the "banner area" as the bottom 30% of the back page

    // Rules for positioning elements
    SUMMARY_TOP_MARGIN_PERCENT: 0.15,   // Pin summary 15% from the top of the back page
    BANNER_BOTTOM_MARGIN_PERCENT: 0.10  // Pin banner 10% from the bottom of the back page
};


// ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
// --- MAIN EXECUTION ---
// ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
run();


/**
 * Main entry point for the script. Manages file discovery, iteration, and logging.
 */
function run() {
    var scriptFile = new File($.fileName);
    var scriptFolder = scriptFile.parent;

    var outputFolder = new Folder(scriptFolder.fsName + "/" + CONFIG.OUTPUT_FOLDER_NAME);
    if (!outputFolder.exists) {
        outputFolder.create();
    }

    var logger = new Logger(outputFolder);
    logger.log("=== Back Page Editor Log ===");
    logger.log("Started: " + new Date().toString());

    var psdFiles = scriptFolder.getFiles("*.psd");
    if (psdFiles.length === 0) {
        logger.log("No PSD files found in: " + scriptFolder.displayName);
        logger.save();
        alert("No PSD files found. See " + CONFIG.LOG_FILE_NAME + " for details.");
        return;
    }

    logger.log("\nFound " + psdFiles.length + " files to process from: " + scriptFolder.displayName);

    var processedCount = 0;
    var errorCount = 0;

    for (var i = 0; i < psdFiles.length; i++) {
        var file = psdFiles[i];
        if (file.parent.name === CONFIG.OUTPUT_FOLDER_NAME) continue;

        var doc = null;
        try {
            doc = app.open(file);
            logger.log("\n--- Processing: " + decodeURI(doc.name) + " ---");
            
            var success = processDocument(doc, logger);

            if (success) {
                var saveFile = new File(outputFolder.fsName + "/" + doc.name);
                var saveOptions = new PhotoshopSaveOptions();
                saveOptions.layers = true;
                doc.saveAs(saveFile, saveOptions, true);
                logger.log("Saved changes to: " + decodeURI(saveFile.name));
                processedCount++;
            } else {
                logger.log("Processing skipped due to missing required elements.");
                errorCount++;
            }

        } catch (e) {
            logger.log("FATAL ERROR processing " + decodeURI(file.name) + ": " + e.message + " (Line: " + e.line + ")");
            errorCount++;
        } finally {
            if (doc) {
                doc.close(SaveOptions.DONOTSAVECHANGES);
            }
        }
    }

    logger.log("\n--- Batch Summary ---");
    logger.log("Successfully processed: " + processedCount + " files.");
    logger.log("Skipped or errored: " + errorCount + " files.");
    logger.log("Log saved to: " + logger.getFilePath());
    logger.save();
    alert("Batch processing complete. See " + CONFIG.LOG_FILE_NAME + " for details.");
}

/**
 * Logger utility to handle log messages and save them to a file.
 * @param {Folder} outputFolder The folder where the log file will be saved.
 */
function Logger(outputFolder) {
    this.logReport = "";
    this.logFile = new File(outputFolder.fsName + "/" + CONFIG.LOG_FILE_NAME);

    this.log = function(msg) { this.logReport += msg + "\n"; };
    this.save = function() {
        try {
            this.logFile.open("w");
            this.logFile.encoding = "UTF-8";
            this.logFile.write(this.logReport);
            this.logFile.close();
        } catch (e) { /* Fail silently */ }
    };
    this.getFilePath = function() { return decodeURI(this.logFile.fsName); };
}

/**
 * Contains the core logic for processing a single document.
 * @param {Document} doc The Photoshop document to process.
 * @param {Logger} logger The logger instance for recording actions.
 * @returns {boolean} True if processing was successful, false if skipped.
 */
function processDocument(doc, logger) {
    var originalUnits = app.preferences.rulerUnits;
    app.preferences.rulerUnits = Units.PIXELS;

    // 1. Find all necessary layers and groups first.
    var backPage = findBackPage(doc, logger);
    if (!backPage) {
        logger.log("Could not identify the 'back page' layer group. Skipping file.");
        app.preferences.rulerUnits = originalUnits;
        return false;
    }

    var summaryLayer = findSummaryLayer(backPage, logger);
    var bannerGroup = findBannerGroup(backPage, logger);

    if (!summaryLayer || !bannerGroup) {
        logger.log("Could not find the 'summary' text layer or the 'banner' group. Skipping file.");
        app.preferences.rulerUnits = originalUnits;
        return false;
    }

    // 2. Perform destructive actions like deletions.
    var titleLayers = findTitleLayers(backPage, logger);
    logger.log("Found " + titleLayers.length + " title layer(s) to delete.");
    for (var i = 0; i < titleLayers.length; i++) {
        logger.log("  - Deleting: '" + titleLayers[i].name + "'");
        titleLayers[i].remove();
    }

    // 3. Calculate and apply new positions based on the top/bottom pinning logic.
    
    // Set text justification first, as it can affect layer bounds.
    if (summaryLayer.textItem.justification !== Justification.CENTER) {
        summaryLayer.textItem.justification = Justification.CENTER;
        logger.log("Set summary text justification to CENTER.");
    }

    var backPageBounds = backPage.bounds;
    var backPageHeight = backPageBounds[3].value - backPageBounds[1].value;
    var backPageCenterX = (backPageBounds[0].value + backPageBounds[2].value) / 2;
    
    // --- Calculate final positions for all elements BEFORE moving anything ---

    // a) Calculate Summary's target position (15% from top).
    var summaryTargetY = backPageBounds[1].value + (backPageHeight * CONFIG.SUMMARY_TOP_MARGIN_PERCENT);
    var summaryWidth = summaryLayer.bounds[2].value - summaryLayer.bounds[0].value;
    var summaryTargetX = backPageCenterX - (summaryWidth / 2); // Keep it horizontally centered.
    
    // b) Calculate Banner's target position (10% from bottom).
    var bannerHeight = bannerGroup.bounds[3].value - bannerGroup.bounds[1].value;
    var bannerTargetBottom = backPageBounds[3].value - (backPageHeight * CONFIG.BANNER_BOTTOM_MARGIN_PERCENT);
    var bannerTargetY = bannerTargetBottom - bannerHeight;
    var bannerWidth = bannerGroup.bounds[2].value - bannerGroup.bounds[0].value;
    var bannerTargetX = backPageCenterX - (bannerWidth / 2); // Keep it horizontally centered.

    // c) Check for an optional background layer.
    var backgroundLayer = findAssociatedBackground(summaryLayer, backPage, logger);
    
    // --- Execute all moves ---

    // Calculate the distance the summary needs to move (the delta).
    var dx = summaryTargetX - summaryLayer.bounds[0].value;
    var dy = summaryTargetY - summaryLayer.bounds[1].value;

    // Move the Summary layer to its final pinned position.
    if (Math.abs(dx) > 0.5 || Math.abs(dy) > 0.5) {
        summaryLayer.translate(dx, dy);
        logger.log("Pinned summary to 15% from top (Δx=" + Math.round(dx) + ", Δy=" + Math.round(dy) + ")");
    }
    
    // If a background exists, move it by the exact same amount as the summary.
    if (backgroundLayer) {
        logger.log("Moving associated background layer '" + backgroundLayer.name + "' with summary.");
        backgroundLayer.translate(dx, dy);
    }

    // Move the Banner to its final pinned position.
    positionLayer(bannerGroup, bannerTargetX, bannerTargetY, logger, "banner");

    app.preferences.rulerUnits = originalUnits;
    return true;
}

/**
 * Moves a layer to a target X and/or Y coordinate in a single translation.
 * @param {ArtLayer|LayerSet} layer The layer to move.
 * @param {number|null} targetX The target left coordinate (from layer.bounds[0]).
 * @param {number|null} targetY The target top coordinate (from layer.bounds[1]).
 * @param {Logger} logger The logger instance.
 * @param {string} name A friendly name for the layer for logging purposes.
 */
function positionLayer(layer, targetX, targetY, logger, name) {
    var dx = targetX - layer.bounds[0].value;
    var dy = targetY - layer.bounds[1].value;
    
    if (Math.abs(dx) > 0.5 || Math.abs(dy) > 0.5) {
        layer.translate(dx, dy);
        if (name === "banner") {
             logger.log("Pinned banner to 10% from bottom (Δx=" + Math.round(dx) + ", Δy=" + Math.round(dy) + ")");
        } else {
             logger.log("Moved " + name + " to its final position (Δx=" + Math.round(dx) + ", Δy=" + Math.round(dy) + ")");
        }
    }
}

// ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
// --- HELPER FUNCTIONS (for finding layers) ---
// ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

function findBackPage(doc, logger) {
    for (var i = 0; i < doc.layerSets.length; i++) {
        var g = doc.layerSets[i];
        var b = g.bounds;
        var w = b[2].value - b[0].value;
        var h = b[3].value - b[1].value;
        if (w > CONFIG.BACKPAGE_MIN_WIDTH && h > CONFIG.BACKPAGE_MIN_HEIGHT && b[0].value < CONFIG.BACKPAGE_MAX_X_POS) {
            logger.log("Identified back page group: '" + g.name + "'");
            return g;
        }
    }
    return null;
}

function findTitleLayers(group, logger) {
    var titles = [];
    var groupBounds = group.bounds;
    var titleZoneEndY = groupBounds[1].value + (groupBounds[3].value - groupBounds[1].value) * CONFIG.TITLE_ZONE_PERCENT;

    function walk(g) {
        for (var i = 0; i < g.artLayers.length; i++) {
            var l = g.artLayers[i];
            if (l.kind === LayerKind.TEXT && l.visible) {
                var layerCenterY = (l.bounds[1].value + l.bounds[3].value) / 2;
                if (layerCenterY < titleZoneEndY) {
                    titles.push(l);
                }
            }
        }
        for (var j = 0; j < g.layerSets.length; j++) {
            walk(g.layerSets[j]);
        }
    }
    walk(group);
    return titles;
}

function findSummaryLayer(group, logger) {
    var bestCandidate = null;
    var maxArea = -1;
    function walk(g) {
        for (var i = 0; i < g.artLayers.length; i++) {
            var l = g.artLayers[i];
            if (l.kind === LayerKind.TEXT && l.visible) {
                var b = l.bounds;
                var area = (b[2].value - b[0].value) * (b[3].value - b[1].value);
                if (area > maxArea) {
                    maxArea = area;
                    bestCandidate = l;
                }
            }
        }
        for (var j = 0; j < g.layerSets.length; j++) {
            walk(g.layerSets[j]);
        }
    }
    walk(group);
    if (bestCandidate) {
        logger.log("Identified summary layer (largest text block): '" + bestCandidate.name + "'");
    }
    return bestCandidate;
}

function findBannerGroup(group, logger) {
    var foundObject = null;
    var groupBounds = group.bounds;
    var bannerZoneStartY = groupBounds[3].value - (groupBounds[3].value - groupBounds[1].value) * CONFIG.BANNER_ZONE_PERCENT;

    function walk(g) {
        if (foundObject) return;
        for (var i = 0; i < g.artLayers.length; i++) {
            var l = g.artLayers[i];
            if (l.kind === LayerKind.SMARTOBJECT && l.visible) {
                var layerCenterY = (l.bounds[1].value + l.bounds[3].value) / 2;
                if (layerCenterY > bannerZoneStartY) {
                    foundObject = l;
                    return;
                }
            }
        }
        for (var j = 0; j < g.layerSets.length; j++) {
            walk(g.layerSets[j]);
        }
    }
    walk(group);
    
    if (!foundObject) return null;

    // Walk up the tree to find the top-level group inside the 'backPage' group
    var bannerGroup = foundObject;
    while (bannerGroup.parent && bannerGroup.parent !== group && bannerGroup.parent.typename === "LayerSet") {
        bannerGroup = bannerGroup.parent;
    }
    logger.log("Identified banner group: '" + bannerGroup.name + "'");
    return bannerGroup;
}

function findAssociatedBackground(textLayer, parentGroup, logger) {
    var textBounds = textLayer.bounds;
    for (var i = 0; i < parentGroup.artLayers.length; i++) {
        var candidate = parentGroup.artLayers[i];
        if (candidate === textLayer || !candidate.visible || candidate.kind !== LayerKind.NORMAL) {
            continue;
        }
        var candBounds = candidate.bounds;
        // Check if the candidate layer fully contains the text layer
        if (candBounds[0].value < textBounds[0].value && candBounds[1].value < textBounds[1].value &&
            candBounds[2].value > textBounds[2].value && candBounds[3].value > textBounds[3].value) {
            
            // Check if the candidate is NOT a full-page background
            var pageBounds = parentGroup.bounds;
            var isFullPage = candBounds[0].value <= pageBounds[0].value && candBounds[1].value <= pageBounds[1].value &&
                             candBounds[2].value >= pageBounds[2].value && candBounds[3].value >= pageBounds[3].value;
            if (!isFullPage) {
                return candidate;
            }
        }
    }
    return null;
}
