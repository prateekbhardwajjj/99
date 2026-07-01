var logReport = "=== Book Cover Logo Replacement Log ===\nStarted: " + new Date().toString() + "\n\n";
 
/**
* Appends a message to the log report.
*/
function log(msg) {
    logReport += msg + "\n";
}
 
/**
* The main function that orchestrates the batch process.
*/
function main() {
    var scriptFile = new File($.fileName);
    var scriptFolder = scriptFile.parent;
    var masterFile = new File(scriptFolder.fsName + "/master.psd");
 
    if (!masterFile.exists) {
        alert("Error: 'master.psd' not found!\n\nPlease make sure a file named 'master.psd' is in the same folder as the script.");
        return;
    }
 
    var psdFiles = scriptFolder.getFiles("*.psd");
    if (psdFiles.length <= 1) { // Account for master.psd itself
        alert("No target PSD files were found in the script's folder:\n" + scriptFolder.displayName);
        return;
    }
 
    var outputFolder = new Folder(scriptFolder.fsName + "/output");
    if (!outputFolder.exists) {
        outputFolder.create();
    }
 
    log("Processing " + (psdFiles.length - 1) + " files from: " + scriptFolder.displayName);
    log("Using master file: " + masterFile.displayName);
 
    var masterDoc = null;
    try {
        masterDoc = open(masterFile);
        var masterLogo = findMasterLogoLayer(masterDoc);
        if (!masterLogo) {
            alert("Error: No 'logo' layer found within 'barcode' group in master.psd");
            return;
        }
        log("Found master logo layer: '" + masterLogo.name + "'");
 
        for (var i = 0; i < psdFiles.length; i++) {
            var currentFile = psdFiles[i];
            if (currentFile.name.toLowerCase() === "master.psd" || currentFile.parent.name === "output") continue;
 
            try {
                var doc = open(currentFile);
                log("\nProcessing: " + doc.name);
                processDocument(doc, masterLogo);
                var saveFile = new File(outputFolder.fsName + "/" + doc.name);
                doc.saveAs(saveFile);
                doc.close(SaveOptions.DONOTSAVECHANGES);
                log("Saved to output: " + saveFile.name);
            } catch (e) {
                log("ERROR processing " + currentFile.name + ": " + e.toString());
                if (app.documents.length > 0 && app.activeDocument.name === currentFile.name) {
                    app.activeDocument.close(SaveOptions.DONOTSAVECHANGES);
                }
            }
        }
    } catch (e) {
        log("ERROR: " + e.toString());
    } finally {
        if (masterDoc) masterDoc.close(SaveOptions.DONOTSAVECHANGES);
        log("\nBatch processing complete.");
        alert(logReport);
    }
}

/**
* Finds the "logo" layer within the "barcode" group in master.psd
*/
function findMasterLogoLayer(masterDoc) {
    // First find the barcode group
    var barcodeGroup = null;
    for (var i = 0; i < masterDoc.layerSets.length; i++) {
        if (masterDoc.layerSets[i].name.toLowerCase() === "barcode") {
            barcodeGroup = masterDoc.layerSets[i];
            break;
        }
    }
    
    if (!barcodeGroup) {
        log("ERROR: No 'barcode' group found in master.psd");
        return null;
    }
    
    // Now find the "logo" layer within the barcode group
    function findLogoInGroup(group) {
        // Check art layers first
        for (var i = 0; i < group.artLayers.length; i++) {
            if (group.artLayers[i].name.toLowerCase() === "logo") {
                return group.artLayers[i];
            }
        }
        // Check layer sets
        for (var j = 0; j < group.layerSets.length; j++) {
            if (group.layerSets[j].name.toLowerCase() === "logo") {
                return group.layerSets[j];
            }
            // Recursively search nested groups
            var found = findLogoInGroup(group.layerSets[j]);
            if (found) return found;
        }
        return null;
    }
    
    return findLogoInGroup(barcodeGroup);
}
 
/**
* Contains the main logic for processing a single open document.
*/
function processDocument(doc, masterLogo) {
    var originalRulerUnits = app.preferences.rulerUnits;
    app.preferences.rulerUnits = Units.PIXELS;
 
    var parts = identifyCoverParts(doc);
    var frontGroup = parts.frontPage;
    var spineGroup = parts.spine;
 
    if (frontGroup) {
        log("Found Front Page group: '" + frontGroup.name + "'");
        editTextLayersWithBy(frontGroup);
        findAndReplaceLogo(frontGroup, masterLogo, "new_front_logo");
    } else {
        log("Warning: Could not identify a Front Page group.");
    }
 
    if (spineGroup) {
        log("Found Spine group: '" + spineGroup.name + "'");
        editTextLayersWithBy(spineGroup);
        findAndReplaceLogo(spineGroup, masterLogo, "new_spine_logo");
    } else {
        log("Warning: Could not identify a Spine group.");
    }
 
    app.preferences.rulerUnits = originalRulerUnits;
}
 
/**
* Identifies the Spine and Front Page groups based on their dimensions.
*/
function identifyCoverParts(doc) {
    var spine, frontPage;
    for (var i = 0; i < doc.layerSets.length; i++) {
        var group = doc.layerSets[i];
        var bounds = group.bounds;
        var width = bounds[2].value - bounds[0].value;
        var height = bounds[3].value - bounds[1].value;
        if (height > 2000) {
            if (width < 500 && width > 50) {
                spine = group;
            } else if (width > 1000) {
                frontPage = group;
            }
        }
    }
    return {
        spine: spine,
        frontPage: frontPage
    };
}
 
/**
* Finds and EDITS any text layers whose content starts with "BY ".
* @param {LayerSet} parentGroup The group to search within.
*/
function editTextLayersWithBy(parentGroup) {
    log("Scanning group '" + parentGroup.name + "' for 'BY' text layers to edit...");
    var layersToEdit = [];
 
    // Inner recursive function to find all matching text layers
    function findLayers(currentGroup) {
        for (var i = 0; i < currentGroup.artLayers.length; i++) {
            var layer = currentGroup.artLayers[i];
            // Check if it's a visible text layer
            if (layer.kind === LayerKind.TEXT && layer.visible) {
                var textContent = layer.textItem.contents.replace(/^\s+|\s+$/g, ''); // Trim whitespace
                if (textContent.substring(0, 3).toLowerCase() === "by ") {
                    layersToEdit.push(layer);
                }
            }
        }
        // Recurse into nested groups
        for (var j = 0; j < currentGroup.layerSets.length; j++) {
            findLayers(currentGroup.layerSets[j]);
        }
    }
 
    findLayers(parentGroup);
 
    if (layersToEdit.length > 0) {
        log("  - Found " + layersToEdit.length + " 'BY' layer(s) to edit.");
        for (var k = 0; k < layersToEdit.length; k++) {
            var layerToEdit = layersToEdit[k];
            var oldText = layerToEdit.textItem.contents;
            // Remove the "BY " part and trim any leading space
            var newText = oldText.replace(/by /i, '').replace(/^\s+/g, '');
            layerToEdit.textItem.contents = newText;
            log("    - Edited layer: '" + layerToEdit.name + "'. New text: '" + newText + "'");
        }
    } else {
        log("  - No 'BY' text layers found to edit.");
    }
}
 
/**
* Calculates the area of a layer from its bounds.
*/
function getLayerArea(layer) {
    var bounds = layer.bounds;
    return (bounds[2].value - bounds[0].value) * (bounds[3].value - bounds[1].value);
}
 
/**
* Advanced logo replacement. Finds all relevant layers, identifies the logo and its
* background ellipse, deletes them, and then places the new logo from master.
*/
function findAndReplaceLogo(parentGroup, masterLogo, newLogoName) {
    log("Scanning group '" + parentGroup.name + "' for logo...");
    var smartObjects = [];
    var pixelLayers = [];
    var shapeLayers = [];

    function traverse(currentGroup) {
        for (var i = 0; i < currentGroup.artLayers.length; i++) {
            var layer = currentGroup.artLayers[i];
            if (!layer.visible) continue;
            if (layer.kind === LayerKind.SMARTOBJECT) smartObjects.push(layer);
            else if (layer.kind === LayerKind.NORMAL) pixelLayers.push(layer);
            else if (layer.kind === LayerKind.SOLIDFILL) shapeLayers.push(layer);
        }
        for (var j = 0; j < currentGroup.layerSets.length; j++) {
            traverse(currentGroup.layerSets[j]);
        }
    }

    traverse(parentGroup);
    log("  - Found: " + smartObjects.length + " Smart Objects, " + pixelLayers.length + " Pixel Layers, " + shapeLayers.length + " Shape Layers.");

    var logoLayer = null;
    if (smartObjects.length > 0) {
        logoLayer = smartObjects[0];
        log("  - Identified logo as Smart Object: '" + logoLayer.name + "'");
    } else if (pixelLayers.length > 1) {
        pixelLayers.sort(function(a, b) {
            return getLayerArea(a) - getLayerArea(b);
        });
        logoLayer = pixelLayers[0];
        log("  - Identified logo as smallest Pixel Layer: '" + logoLayer.name + "'");
    }

    if (!logoLayer) {
        log("LOGO SEARCH FAILED: Could not identify a suitable logo layer in '" + parentGroup.name + "'.");
        return;
    }

    // Remove nearby ellipse shape (for both front and spine)
    if (shapeLayers.length > 0) {
        var logoCenter = getLayerCenter(logoLayer);
        var closestShape = null;
        var minDistance = Infinity;
        for (var k = 0; k < shapeLayers.length; k++) {
            var shapeCenter = getLayerCenter(shapeLayers[k]);
            var distance = Math.sqrt(Math.pow(logoCenter.x - shapeCenter.x, 2) + Math.pow(logoCenter.y - shapeCenter.y, 2));
            if (distance < minDistance) {
                minDistance = distance;
                closestShape = shapeLayers[k];
            }
        }
        if (closestShape) {
            log("  - Found nearby shape layer: '" + closestShape.name + "'. Deleting.");
            closestShape.remove();
        }
    }

    replaceLogo(logoLayer, masterLogo, newLogoName);
}

 
/**
* The core replacement function. Replaces a specific layer with the master logo.
*/
function replaceLogo(oldLogoLayer, masterLogo, newLogoName) {
    var bounds = oldLogoLayer.bounds;
    var oldWidth = bounds[2].value - bounds[0].value;
    var oldHeight = bounds[3].value - bounds[1].value;
    var oldCenterX = bounds[0].value + (oldWidth / 2);
    var oldCenterY = bounds[1].value + (oldHeight / 2);
 
    log("  - Deleting old logo: '" + oldLogoLayer.name + "'");
    var targetDoc = app.activeDocument;
    
    // Store the parent group and layer index for proper positioning
    var parentGroup = oldLogoLayer.parent;
    var layerIndex = getLayerIndex(oldLogoLayer);
    
    // Get the master document
    var masterDoc = masterLogo.parent;
    while (masterDoc.parent && masterDoc.parent.typename === "LayerSet") {
        masterDoc = masterDoc.parent;
    }
    if (masterDoc.typename === "LayerSet") {
        masterDoc = masterDoc.parent;
    }
    
    // Remove the old logo
    oldLogoLayer.remove();
 
    // Switch to master document and duplicate ONLY the logo layer
    app.activeDocument = masterDoc;
    var duplicatedLogo = masterLogo.duplicate(targetDoc);
    app.activeDocument = targetDoc;
    
    // Move the duplicated logo to the correct position in layer stack
    if (layerIndex === 0) {
        // If it was the first layer, place it at the beginning
        duplicatedLogo.move(parentGroup, ElementPlacement.PLACEATBEGINNING);
    } else {
        // Otherwise, place it after the layer that's now at the old position
        var referenceLayer = null;
        if (layerIndex <= parentGroup.artLayers.length) {
            referenceLayer = parentGroup.artLayers[layerIndex - 1];
        } else if (parentGroup.artLayers.length > 0) {
            referenceLayer = parentGroup.artLayers[parentGroup.artLayers.length - 1];
        }
        
        if (referenceLayer) {
            duplicatedLogo.move(referenceLayer, ElementPlacement.PLACEAFTER);
        } else {
            duplicatedLogo.move(parentGroup, ElementPlacement.PLACEATBEGINNING);
        }
    }
 
    if (newLogoName === "new_front_logo") {
        var doc = app.activeDocument;
        var pixelsPerMm = doc.resolution / 25.4;
        var targetSizePx = Math.round(8 * pixelsPerMm); // 8mm box

        var newBounds = duplicatedLogo.bounds;
        var newWidth = newBounds[2].value - newBounds[0].value;
        var newHeight = newBounds[3].value - newBounds[1].value;

        var scaleFactor = Math.min(targetSizePx / newWidth, targetSizePx / newHeight) * 100;
        duplicatedLogo.resize(scaleFactor, scaleFactor, AnchorPosition.MIDDLECENTER);
        log("  - Resized new front logo proportionally to fit within 8x8mm.");
    } else {
        var newBounds = duplicatedLogo.bounds;
        var newWidth = newBounds[2].value - newBounds[0].value;
        var newHeight = newBounds[3].value - newBounds[1].value;

        var scaleFactor = Math.min(oldWidth / newWidth, oldHeight / newHeight) * 100;
        duplicatedLogo.resize(scaleFactor, scaleFactor, AnchorPosition.MIDDLECENTER);
        log("  - Resized new spine logo proportionally to match old logo area.");
    }

 
    var finalBounds = duplicatedLogo.bounds;
    var finalWidth = finalBounds[2].value - finalBounds[0].value;
    var finalHeight = finalBounds[3].value - finalBounds[1].value;
    var deltaX = oldCenterX - (finalBounds[0].value + finalWidth / 2);
    var deltaY = oldCenterY - (finalBounds[1].value + finalHeight / 2);
    duplicatedLogo.translate(deltaX, deltaY);
    log("  - Positioned new logo at center of old logo.");
 
    duplicatedLogo.name = newLogoName;
    log("Successfully placed new logo from master.");
}

/**
* Helper function to get the index of a layer within its parent group
*/
function getLayerIndex(layer) {
    var parent = layer.parent;
    for (var i = 0; i < parent.artLayers.length; i++) {
        if (parent.artLayers[i] === layer) {
            return i;
        }
    }
    return 0;
}
 
/**
* Gets the center coordinates of a layer.
*/
function getLayerCenter(layer) {
    var bounds = layer.bounds;
    var width = bounds[2].value - bounds[0].value;
    var height = bounds[3].value - bounds[1].value;
    return {
        x: bounds[0].value + (width / 2),
        y: bounds[1].value + (height / 2)
    };
}
 
main();