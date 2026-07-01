// === Logger Function ===

function logToFile(message) {

    var logFile = new File(scriptFolder + "/script_logs.txt");

    try {

        logFile.open("a"); // Append mode

        logFile.writeln(new Date().toLocaleString() + ": " + message);

    } catch (e) {

        alert("Logging failed: " + e + "\nOriginal message: " + message);

    } finally {

        if (logFile.isOpen) {

            logFile.close();

        }

    }

}
 
// === Setup Paths ===

var scriptFile = new File($.fileName);

var scriptFolder = scriptFile.parent;

var outputFolder = new Folder(scriptFolder.fsName + "/output");

if (!outputFolder.exists) {

    outputFolder.create();

}
 
// === Photoshop Action Names ===

var actionSetName = "color";          // Name of your action set

var assignAction = "assignprofile2";  // Action to convert RGB → CMYK

var pdfAction = "pdf";                // Action to export as PDF
 
// === Process Each PSD File ===

try {

    var psdFiles = scriptFolder.getFiles("*.psd");
 
    if (psdFiles.length === 0) {

        throw new Error("No PSD files found in folder: " + scriptFolder.fsName);

    }
 
    logToFile("=== Starting Batch CMYK + PDF Export ===");

    logToFile("Found " + psdFiles.length + " PSD files.");
 
    for (var i = 0; i < psdFiles.length; i++) {

        var file = psdFiles[i];

        if (file.name.toLowerCase() === "master.psd" || file.parent.name === "output") continue;
 
        try {

            logToFile("\nOpening file: " + file.name);

            var doc = app.open(file);
 
            logToFile("Running action: " + assignAction);

            app.doAction(assignAction, actionSetName);
 
            logToFile("Running action: " + pdfAction);

            app.doAction(pdfAction, actionSetName);
 
            doc.close(SaveOptions.DONOTSAVECHANGES);

            logToFile("Closed without saving PSD. PDF saved via action.");
 
        } catch (innerErr) {

            logToFile("ERROR processing file " + file.name + ": " + innerErr.message);

            if (app.documents.length > 0) {

                app.activeDocument.close(SaveOptions.DONOTSAVECHANGES);

            }

        }

    }
 
    logToFile("\n=== Batch Export Complete ===");
 
} catch (mainErr) {

    logToFile("FATAL ERROR: " + mainErr.message + " (Line " + mainErr.line + ")");

    alert("Script Error: " + mainErr.message + "\nCheck script_logs.txt for details.");

}

 