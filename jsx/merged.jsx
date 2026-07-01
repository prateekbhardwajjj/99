var scriptFolder = new File($.fileName).parent;
 
var temp1 = new Folder(scriptFolder + "/temp1");

var temp2 = new Folder(scriptFolder + "/temp2");

var temp3 = new Folder(scriptFolder + "/temp3");

var finalOutput = new Folder(scriptFolder + "/final_output");
 
// === Create or clear temp folders ===

var tempFolders = [temp1, temp2, temp3, finalOutput];

for (var t = 0; t < tempFolders.length; t++) {

    var folder = tempFolders[t];

    if (!folder.exists) {

        folder.create();

    } else {

        var files = folder.getFiles("*.psd");

        for (var j = 0; j < files.length; j++) {

            try { files[j].remove(); } catch (e) {}

        }

    }

}
 
// === STEP 1: Run spine.jsx ===

alert("Step 1: Running spine.jsx");

ensureOutputFolder();

$.evalFile(new File(scriptFolder + "/spine.jsx"));

moveOutputs(new Folder(scriptFolder + "/output"), temp1);
 
// === STEP 2: Run summary.jsx ===

alert("Step 2: Running summary.jsx");

copyFiles(temp1, scriptFolder);

ensureOutputFolder();

$.evalFile(new File(scriptFolder + "/summary (1).jsx"));

moveOutputs(new Folder(scriptFolder + "/output"), temp2);
 
// === STEP 3: Run banner.jsx ===

alert("Step 3: Running banner.jsx");

copyFiles(temp2, scriptFolder);

ensureOutputFolder();

$.evalFile(new File(scriptFolder + "/banner.jsx"));

moveOutputs(new Folder(scriptFolder + "/output"), temp3);
 
// === STEP 4: Run Bywithlogo.jsx ===

alert("Step 4: Running Bywithlogo.jsx");

copyFiles(temp3, scriptFolder);

ensureOutputFolder();

$.evalFile(new File(scriptFolder + "/Bywithlogo (1).jsx"));

moveOutputs(new Folder(scriptFolder + "/output"), finalOutput);
 
alert("✅ All steps completed!\nFinal PSDs saved in:\n" + finalOutput.fsName);
 
// === Function: Move PSDs from /output to next temp folder ===

function moveOutputs(outputFolder, targetFolder) {

    if (!outputFolder.exists) return;

    var files = outputFolder.getFiles("*.psd");

    for (var i = 0; i < files.length; i++) {

        var dest = new File(targetFolder + "/" + files[i].name);

        try {

            files[i].copy(dest);

            files[i].remove();

        } catch (e) {}

    }

    try { outputFolder.remove(); } catch (e) {}

}
 
// === Function: Copy PSDs from tempX to working folder ===

function copyFiles(fromFolder, toFolder) {

    var files = fromFolder.getFiles("*.psd");

    for (var i = 0; i < files.length; i++) {

        var f = files[i];

        var dest = new File(toFolder + "/" + f.name);

        try { f.copy(dest); } catch (e) { alert("Copy failed: " + f.name); }

    }

}
 
// === Function: Ensure /output folder exists ===

function ensureOutputFolder() {

    var out = new Folder(scriptFolder + "/output");

    if (!out.exists) out.create();

}

 