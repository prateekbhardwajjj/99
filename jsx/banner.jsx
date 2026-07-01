// banner_with_metadata.jsx
// Enhanced to read metadata.csv, process multiple PSDs with dynamic values, error handling, and per-file PNGs in inputpngs

var logReport = "=== Banner Script Log ===\nStarted: " + new Date().toString() + "\n\n";

function log(msg) {
    logReport += msg + "\n";
}

// Global variables for dynamic metadata values
var dynamicPriceText     = "";
var dynamicCodePriceText = "";
var dynamicIsbnRaw       = "";

function main() {
    var scriptFile    = new File($.fileName),
        scriptFolder  = scriptFile.parent,
        masterFile    = new File(scriptFolder.fsName + "/master.psd"),
        pngFolderPath = scriptFolder.fsName + "/inputpngs";

    // --- Load metadata CSV ---
    var csvFile = new File(scriptFolder.fsName + "/metadata.csv");
    if (!csvFile.exists) {
        alert("Error: metadata.csv not found!");
        return;
    }
    var metadata = {};
    csvFile.open("r");
    var headerLine = csvFile.readln();
    var headers = headerLine.split(",");
    for (var h = 0; h < headers.length; h++) {
        var hdr = headers[h].replace(/^[\s\uFEFF\xA0]+|[\s\uFEFF\xA0]+$/g, "");
        headers[h] = hdr.toLowerCase();
    }
    while (!csvFile.eof) {
        var line = csvFile.readln();
        if (!line) continue;
        var cols = line.split(",");
        var entry = {};
        for (var i = 0; i < headers.length; i++) {
            var key = headers[i];
            var val = (cols[i] !== undefined)
                ? cols[i].replace(/^[\s\uFEFF\xA0]+|[\s\uFEFF\xA0]+$/g, "")
                : "";
            entry[key] = val;
        }
        if (entry["psd"]) {
            metadata[ entry["psd"] ] = entry;
        }
    }
    csvFile.close();
    var entryCount = 0;
    for (var key in metadata) {
        if (metadata.hasOwnProperty(key)) entryCount++;
    }
    log("Loaded metadata for " + entryCount + " entries.");

    // --- Prepare folders ---
    var outputFolder = new Folder(scriptFolder.fsName + "/output");
    if (!outputFolder.exists) outputFolder.create();
    var errorFolder = new Folder(scriptFolder.fsName + "/error");
    if (!errorFolder.exists) errorFolder.create();

    log("Started processing...");

    if (!masterFile.exists) {
        alert("Error: master.psd not found!");
        return;
    }
    var masterDoc = open(masterFile);
    var masterBanner = findMasterBarcodeLayer(masterDoc);
    if (!masterBanner) {
        alert("Error: 'barcode' layer missing in master");
        return;
    }

    // Process each PSD entry
    for (var psdName in metadata) {
        if (!metadata.hasOwnProperty(psdName)) continue;
        var data = metadata[psdName];
        var f = new File(scriptFolder.fsName + "/" + psdName);
        if (!f.exists) {
            log("Missing file: " + psdName);
            continue;
        }
        log("\nProcessing: " + psdName);
        try {
            var doc = open(f);
            var backPage = identifyBackPage(doc);
            if (!backPage) {
                log("  Skipped (no back page).");
                doc.close(SaveOptions.DONOTSAVECHANGES);
                continue;
            }
            removeOldBarcodeLayersByPosition(backPage);

            app.activeDocument = masterDoc;
            var dup = masterBanner.duplicate(doc);
            app.activeDocument = doc;
            var grp = backPage.layerSets.add();
            grp.name = "barcode";
            moveAllLeafLayersToGroup(dup, grp);
            dup.remove();

            // Assign dynamic metadata values
            dynamicPriceText     = data["price"];
            dynamicCodePriceText = data["code price"];
            dynamicIsbnRaw       = data["isbn"];

            // Use per-file PNG
            var baseName = psdName.replace(/\.psd$/i, ""),
                pngPath = pngFolderPath + "/" + baseName + ".png";
            if (!(new File(pngPath)).exists) {
                log("  Warning: PNG not found for " + baseName + ". Expected at: " + pngPath);
            }
            replaceVectorSmartObjectWithPNG(grp, pngPath);

            var saveFile = new File(outputFolder.fsName + "/" + doc.name);
            doc.saveAs(saveFile);
            log("  Saved: " + saveFile.name);
            doc.close(SaveOptions.DONOTSAVECHANGES);
        } catch (e) {
            log("ERROR processing " + psdName + ": " + e);
            if (doc) doc.close(SaveOptions.DONOTSAVECHANGES);
            try {
                f.copy(errorFolder.fsName + "/" + f.name);
                f.remove();
                log("  Moved to error folder: " + f.name);
            } catch (merr) {
                log("  ERROR moving file: " + merr);
            }
        }
    }

    masterDoc.close(SaveOptions.DONOTSAVECHANGES);
    log("\nFinished");
    alert(logReport);
}

// Helper: Find 'barcode' layer or group in master PSD
function findMasterBarcodeLayer(doc) {
    for (var i = 0; i < doc.layerSets.length; i++) {
        if (doc.layerSets[i].name.toLowerCase() === "barcode") {
            return doc.layerSets[i];
        }
    }
    for (var j = 0; j < doc.artLayers.length; j++) {
        if (doc.artLayers[j].name.toLowerCase() === "barcode") {
            return doc.artLayers[j];
        }
    }
    return null;
}

// Helper: Move all artLayers from src into dst group
function moveAllLeafLayersToGroup(src, dst) {
    for (var i = src.layers.length - 1; i >= 0; i--) {
        var L = src.layers[i];
        if (L.typename === "ArtLayer") {
            L.move(dst, ElementPlacement.INSIDE);
        } else {
            moveAllLeafLayersToGroup(L, dst);
        }
    }
}

// Helper: Identify the 'back page' group based on bounds
function identifyBackPage(doc) {
    for (var i = 0; i < doc.layerSets.length; i++) {
        var g = doc.layerSets[i], b = g.bounds,
            w = b[2].value - b[0].value,
            h = b[3].value - b[1].value;
        if (h > 2000 && w > 1000 && b[0].value < 50) {
            return g;
        }
    }
    return null;
}

// Helper: Remove existing barcode artLayers by position threshold
function removeOldBarcodeLayersByPosition(g) {
    var removed = false;
    for (var i = g.artLayers.length - 1; i >= 0; i--) {
        var L = g.artLayers[i], b = L.bounds;
        if (b[0].as("px") > 300 && b[0].as("px") < 1400 && b[1].as("px") > 1500) {
            L.remove();
            removed = true;
        }
    }
    for (var j = 0; j < g.layerSets.length; j++) {
        removeOldBarcodeLayersByPosition(g.layerSets[j]);
    }
    if (removed) log("  Old banner layers removed");
}

// Helper: Replace vector smart object with given PNG and add metadata text
function replaceVectorSmartObjectWithPNG(barcodeGroup, pngPath) {
    var doc = barcodeGroup.parent.parent;
    app.activeDocument = doc;

    // SETTINGS: independent paddings (original)
    var padLeft      = 20,
        padRight     = 60,
        padTop       = 40,
        padBottom    = 15;
    var labelFontSize   = 9,
        stretchX        = 160,
        stretchY        = 170;
    var overallGroupScale = 110,
        labelOffsetX      = -210,
        labelOffsetY      = 15;
    var labelStretchX   = 150,
        labelStretchY   = 100;

    // Update existing price/code text
    for (var k = 0; k < barcodeGroup.artLayers.length; k++) {
        var T = barcodeGroup.artLayers[k];
        if (T.kind !== LayerKind.TEXT) continue;
        var txt = T.textItem.contents;
        if (txt.charAt(0) === "$") {
            T.textItem.contents = dynamicPriceText;
        } else if (txt.indexOf("00") === 0) {
            T.textItem.contents = dynamicCodePriceText;
        }
    }

    // Remove vector smart object and rebuild using per-file PNG
    for (var i = barcodeGroup.artLayers.length - 1; i >= 0; i--) {
        var L = barcodeGroup.artLayers[i];
        if (L.name.toLowerCase() !== "vector smart object") continue;

        var b = L.bounds,
            left    = b[0].as("px"),
            top     = b[1].as("px"),
            right   = b[2].as("px"),
            bottom  = b[3].as("px"),
            targetW = right - left,
            targetH = bottom - top;

        L.remove();
        app.activeDocument = doc;

        // Create subgroup for new barcode elements
        var sub = barcodeGroup.layerSets.add();
        sub.name = "barcode";

        // Open the per-file PNG
        var pngFile = new File(pngPath);
        var pngDoc  = app.open(pngFile);
        pngDoc.resizeImage(UnitValue(targetW, "px"), UnitValue(targetH, "px"), null, ResampleMethod.BICUBIC);
        pngDoc.selection.selectAll();
        pngDoc.selection.copy();
        pngDoc.close(SaveOptions.DONOTSAVECHANGES);
        app.activeDocument = doc;

        // Paste PNG to document
        var pasted = doc.paste();
        pasted.name = "barcodepng";
        pasted.resize(stretchX, stretchY, AnchorPosition.MIDDLECENTER);
        app.activeDocument = doc;

        var pw = pasted.bounds[2].as("px") - pasted.bounds[0].as("px"),
            ph = pasted.bounds[3].as("px") - pasted.bounds[1].as("px");

        // Compute background box using original paddings
        var bgW = pw + padLeft + padRight,
            bgH = padTop + labelFontSize + ph + padBottom,
            bgL = left - padLeft,
            bgT = top - padTop - labelFontSize;

        var bg = doc.artLayers.add();
        bg.name = "barcode_background";
        doc.selection.select([
            [bgL,        bgT],
            [bgL + bgW,  bgT],
            [bgL + bgW,  bgT + bgH],
            [bgL,        bgT + bgH]
        ]);
        var white = new SolidColor();
        white.rgb.red   = 255;
        white.rgb.green = 255;
        white.rgb.blue  = 255;
        app.foregroundColor = white;
        doc.selection.fill(white);
        doc.selection.deselect();

        // ISBN label (using dynamic metadata)
        var isbnLayer = doc.artLayers.add();
        isbnLayer.kind              = LayerKind.TEXT;
        var isbnRaw = dynamicIsbnRaw;
        var isbnFormatted = "ISBN " +
            isbnRaw.slice(0,3) + "-" +
            isbnRaw.slice(3,5) + "-" +
            isbnRaw.slice(5,9) + "-" +
            isbnRaw.slice(9,12) + "-" +
            isbnRaw.slice(12);
        isbnLayer.textItem.contents  = isbnFormatted;
        isbnLayer.textItem.size      = labelFontSize;
        isbnLayer.textItem.fauxBold  = true;
        isbnLayer.name               = "barcode_label";
        isbnLayer.textItem.position  = [
            bgL + bgW/2 + labelOffsetX,
            bgT + padTop/2 + labelFontSize/2 + labelOffsetY
        ];
        isbnLayer.resize(labelStretchX, labelStretchY, AnchorPosition.MIDDLECENTER);

        // Position pasted PNG inside box
        pasted.translate(
            (bgL + padLeft) - pasted.bounds[0].as("px"),
            (bgT + padTop + labelFontSize) - pasted.bounds[1].as("px")
        );

        // Assemble all elements into subgroup
        bg.move(sub, ElementPlacement.PLACEATBEGINNING);
        isbnLayer.move(sub, ElementPlacement.INSIDE);
        pasted.move(sub, ElementPlacement.INSIDE);

        // Scale & center subgroup using original logic
        var gb     = sub.bounds,
            gLeft  = gb[0].as("px"),
            gTop   = gb[1].as("px"),
            gRight = gb[2].as("px"),
            gBottom= gb[3].as("px"),
            gW     = gRight - gLeft,
            gH     = gBottom - gTop,
            gCX    = gLeft + gW/2,
            gCY    = gTop  + gH/2;

        var sX = (targetW / gW) * overallGroupScale,
            sY = (targetH / gH) * overallGroupScale;

        sub.resize(sX, sY, AnchorPosition.MIDDLECENTER);
        sub.translate(left + targetW/2 - gCX, top + targetH/2 - gCY);
    }
}
// Set ruler units and run
app.preferences.rulerUnits = Units.PIXELS;
main();
