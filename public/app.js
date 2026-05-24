document.addEventListener("DOMContentLoaded", () => {
    // UI Elements
    const form = document.getElementById("generator-form");
    const generateBtn = document.getElementById("generate-btn");
    const logTerminal = document.getElementById("log-terminal");
    const progressBar = document.getElementById("progress-bar");
    
    // Sliders & Readouts
    const speedInput = document.getElementById("speed");
    const speedVal = document.getElementById("speed-val");
    const duckingInput = document.getElementById("ducking");
    const duckingVal = document.getElementById("ducking-val");
    const fontSizeInput = document.getElementById("font-size");
    const fontSizeVal = document.getElementById("font-size-val");
    const colorInput = document.getElementById("highlight-color");
    const colorText = document.querySelector(".color-text");
    
    // Selectors & Form inputs
    const musicSelect = document.getElementById("music");
    const aspectSelect = document.getElementById("aspect-ratio");
    const subjectAnimationSelect = document.getElementById("subject-animation");
    const enable3dParallaxSelect = document.getElementById("enable-3d-parallax");
    const animationSpeedInput = document.getElementById("animation-speed");
    const animationSpeedVal = document.getElementById("animation-speed-val");
    const parallaxIntensityInput = document.getElementById("parallax-intensity");
    const parallaxIntensityVal = document.getElementById("parallax-intensity-val");
    
    // Drag-and-drop Upload controls
    const uploadDropzone = document.getElementById("upload-dropzone");
    const productFileInput = document.getElementById("product-file-input");
    const uploadPreview = document.getElementById("upload-preview");
    const previewImg = document.getElementById("preview-img");
    const removeUploadBtn = document.getElementById("remove-upload-btn");
    const uploadedProductPath = document.getElementById("uploaded-product-path");
    const dropzoneText = document.getElementById("dropzone-text");
    const dropzoneIcon = uploadDropzone.querySelector(".dropzone-icon");
    
    // Video Player & Metadata
    const videoContainer = document.querySelector(".video-container");
    const placeholderBox = document.getElementById("placeholder-box");
    const outputPlayer = document.getElementById("output-player");
    const metadataBox = document.getElementById("metadata-box");
    const metaTitle = document.getElementById("meta-title");
    const metaDesc = document.getElementById("meta-desc");
    const uploadBtn = document.getElementById("upload-btn");
    const downloadBtn = document.getElementById("download-btn");

    let currentVideoFile = "";

    // Connect YouTube Account Action
    window.connectYouTubeAccount = async function() {
        if (!confirm("This will launch a Chromium browser window where you can log in to your Google Account. Once you log in, manually CLOSE the browser window to save your session. Proceed?")) return;
        
        try {
            addLogLine("Initializing YouTube Login Browser...", "info");
            const res = await fetch("/api/uploader/login/youtube");
            if (!res.ok) throw new Error("Failed to trigger login window.");
            const data = await res.json();
            addLogLine(data.message, "success");
        } catch (err) {
            addLogLine(`❌ Connect Account failed: ${err.message}`, "error");
        }
    };

    // 1. Slider Event Listeners
    speedInput.addEventListener("input", (e) => {
        speedVal.textContent = `${parseFloat(e.target.value).toFixed(2)}x`;
    });

    duckingInput.addEventListener("input", (e) => {
        duckingVal.textContent = `${e.target.value}dB`;
    });

    fontSizeInput.addEventListener("input", (e) => {
        fontSizeVal.textContent = `${e.target.value}px`;
    });

    colorInput.addEventListener("input", (e) => {
        colorText.textContent = e.target.value.toUpperCase();
    });

    animationSpeedInput.addEventListener("input", (e) => {
        animationSpeedVal.textContent = `${parseFloat(e.target.value).toFixed(1)}x`;
    });

    parallaxIntensityInput.addEventListener("input", (e) => {
        parallaxIntensityVal.textContent = parseFloat(e.target.value).toFixed(1);
    });

    // 2. Dynamic Aspect Ratio Canvas Toggle
    function updateContainerAspectRatio() {
        const ratio = aspectSelect.value;
        // Reset ratio classes
        videoContainer.classList.remove("ratio-9-16", "ratio-16-9", "ratio-1-1");
        
        if (ratio === "16:9") {
            videoContainer.classList.add("ratio-16-9");
        } else if (ratio === "1:1") {
            videoContainer.classList.add("ratio-1-1");
        } else {
            videoContainer.classList.add("ratio-9-16");
        }
    }
    
    aspectSelect.addEventListener("change", updateContainerAspectRatio);
    updateContainerAspectRatio(); // Initial state setup

    // 3. Workspace Mode Switch System
    window.switchWorkspace = function(mode) {
        const workspaceModeInput = document.getElementById("workspace-mode");
        const btnStory = document.getElementById("workspace-story");
        const btnDoc = document.getElementById("workspace-doc");
        const btnPromo = document.getElementById("workspace-promo");
        const btnClipper = document.getElementById("workspace-clipper");
        const storyFields = document.getElementById("story-mode-fields");
        const docFields = document.getElementById("doc-mode-fields");
        const promoFields = document.getElementById("promo-mode-fields");
        const clipperFields = document.getElementById("clipper-mode-fields");

        // Sections only relevant for Story/Promo/Doc generation (not Clipper)
        const storyOnlySections = [
            document.getElementById("motion-section"),
            document.getElementById("parallax-section"),
            document.getElementById("vocal-section"),
            document.getElementById("audio-section"),
        ];
        const generateBtn = document.getElementById("generate-btn");

        workspaceModeInput.value = mode;
        if (mode === "story") {
            btnStory.classList.add("active");
            btnDoc.classList.remove("active");
            btnPromo.classList.remove("active");
            btnClipper.classList.remove("active");
            storyFields.style.display = "block";
            docFields.style.display = "none";
            promoFields.style.display = "none";
            clipperFields.style.display = "none";
            storyOnlySections.forEach(el => { if (el) el.style.display = ""; });
            generateBtn.querySelector(".button-content").textContent = "Compile Video Short";

            document.getElementById("prompt").setAttribute("required", "required");
            document.getElementById("product-name").removeAttribute("required");
            document.getElementById("promo-prompt").removeAttribute("required");
            document.getElementById("clipper-url").removeAttribute("required");
            document.getElementById("uploaded-doc-path").removeAttribute("required");
        } else if (mode === "doc") {
            btnStory.classList.remove("active");
            btnDoc.classList.add("active");
            btnPromo.classList.remove("active");
            btnClipper.classList.remove("active");
            storyFields.style.display = "none";
            docFields.style.display = "block";
            promoFields.style.display = "none";
            clipperFields.style.display = "none";
            storyOnlySections.forEach(el => { if (el) el.style.display = ""; });
            generateBtn.querySelector(".button-content").textContent = "Compile Video Short";

            document.getElementById("prompt").removeAttribute("required");
            document.getElementById("product-name").removeAttribute("required");
            document.getElementById("promo-prompt").removeAttribute("required");
            document.getElementById("clipper-url").removeAttribute("required");
            document.getElementById("uploaded-doc-path").setAttribute("required", "required");
        } else if (mode === "promo") {
            btnStory.classList.remove("active");
            btnDoc.classList.remove("active");
            btnPromo.classList.add("active");
            btnClipper.classList.remove("active");
            storyFields.style.display = "none";
            docFields.style.display = "none";
            promoFields.style.display = "block";
            clipperFields.style.display = "none";
            storyOnlySections.forEach(el => { if (el) el.style.display = ""; });
            generateBtn.querySelector(".button-content").textContent = "Compile Video Short";

            document.getElementById("prompt").removeAttribute("required");
            document.getElementById("product-name").setAttribute("required", "required");
            document.getElementById("promo-prompt").setAttribute("required", "required");
            document.getElementById("clipper-url").removeAttribute("required");
            document.getElementById("uploaded-doc-path").removeAttribute("required");
        } else {
            // Clipper mode
            btnStory.classList.remove("active");
            btnDoc.classList.remove("active");
            btnPromo.classList.remove("active");
            btnClipper.classList.add("active");
            storyFields.style.display = "none";
            docFields.style.display = "none";
            promoFields.style.display = "none";
            clipperFields.style.display = "block";
            storyOnlySections.forEach(el => { if (el) el.style.display = "none"; });
            generateBtn.querySelector(".button-content").textContent = "Generate Selected Clips";

            document.getElementById("prompt").removeAttribute("required");
            document.getElementById("product-name").removeAttribute("required");
            document.getElementById("promo-prompt").removeAttribute("required");
            document.getElementById("clipper-url").setAttribute("required", "required");
            document.getElementById("uploaded-doc-path").removeAttribute("required");
        }
    };

    // 4. Clipper Analysis Mode
    let clipperDiscoveredClips = [];
    
    window.analyzeClipper = async function() {
        const urlInput = document.getElementById("clipper-url");
        if (!urlInput.value) return alert("Please paste a valid YouTube URL first.");
        
        const btn = document.getElementById("analyze-clipper-btn");
        const container = document.getElementById("clipper-results-container");
        const listDiv = document.getElementById("clipper-clips-list");
        
        btn.textContent = "⏳ Extracting subs & analyzing with Ollama...";
        btn.disabled = true;
        container.style.display = "none";
        listDiv.innerHTML = "";
        
        try {
            const res = await fetch("/api/clipper/analyze", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ url: urlInput.value })
            });
            const data = await res.json();
            
            if (!res.ok) throw new Error(data.detail || "Analysis failed");
            
            clipperDiscoveredClips = data.clips;
            
            clipperDiscoveredClips.forEach((clip, index) => {
                const div = document.createElement("div");
                div.style.background = "rgba(0,0,0,0.3)";
                div.style.padding = "10px";
                div.style.borderRadius = "5px";
                div.style.display = "flex";
                div.style.alignItems = "flex-start";
                div.style.gap = "10px";
                
                div.innerHTML = `
                    <input type="checkbox" id="clip-${index}" value="${index}" checked style="margin-top: 4px; accent-color: #FFE600; width: 18px; height: 18px;">
                    <div>
                        <label for="clip-${index}" style="color: white; font-weight: bold; cursor: pointer; display: block; margin-bottom: 4px;">
                            ${clip.start_time} - ${clip.end_time} | ${clip.title} <span style="color: #FFE600;">(Score: ${clip.viral_score})</span>
                        </label>
                        <p style="margin: 0; font-size: 0.85rem; color: #ccc;">${clip.summary}</p>
                    </div>
                `;
                listDiv.appendChild(div);
            });
            
            container.style.display = "block";
        } catch (err) {
            alert("Error during analysis: " + err.message);
        } finally {
            btn.textContent = "🔍 Analyze Video for Viral Moments";
            btn.disabled = false;
        }
    };

    // 5. Drag & Drop File Upload Handler
    uploadDropzone.addEventListener("click", (e) => {
        // Prevent infinite loop from the file input's own bubbling click
        if (e.target === productFileInput) return;
        
        if (e.target !== removeUploadBtn && !removeUploadBtn.contains(e.target)) {
            productFileInput.click();
        }
    });

    productFileInput.addEventListener("change", (e) => {
        if (e.target.files.length > 0) {
            handleFileUpload(e.target.files[0]);
        }
    });

    uploadDropzone.addEventListener("dragover", (e) => {
        e.preventDefault();
        uploadDropzone.classList.add("dragover");
    });

    uploadDropzone.addEventListener("dragleave", () => {
        uploadDropzone.classList.remove("dragover");
    });

    uploadDropzone.addEventListener("drop", (e) => {
        e.preventDefault();
        uploadDropzone.classList.remove("dragover");
        if (e.dataTransfer.files.length > 0) {
            handleFileUpload(e.dataTransfer.files[0]);
        }
    });

    async function handleFileUpload(file) {
        const formData = new FormData();
        formData.append("file", file);
        
        const originalText = dropzoneText.textContent;
        dropzoneText.textContent = "Uploading to marketing studio...";
        
        try {
            const res = await fetch("/api/upload-product", {
                method: "POST",
                body: formData
            });
            
            if (!res.ok) throw new Error("Upload failed.");
            const data = await res.json();
            
            uploadedProductPath.value = data.filepath;
            
            // Show preview image
            const reader = new FileReader();
            reader.onload = (e) => {
                previewImg.src = e.target.result;
                dropzoneText.style.display = "none";
                dropzoneIcon.style.display = "none";
                uploadPreview.style.display = "flex";
            };
            reader.readAsDataURL(file);
            
            addLogLine(`Uploaded product successfully: ${file.name}`, "success");
        } catch (err) {
            console.error(err);
            dropzoneText.textContent = "Upload failed! Try again.";
            addLogLine(`❌ Product upload failed: ${err.message}`, "error");
        }
    }

    removeUploadBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        productFileInput.value = "";
        uploadedProductPath.value = "";
        previewImg.src = "";
        uploadPreview.style.display = "none";
        dropzoneText.style.display = "block";
        dropzoneIcon.style.display = "block";
        dropzoneText.textContent = "Drag & drop photo or click to browse";
    });

    // 5b. Document Drag & Drop File Upload Handler
    const docUploadDropzone = document.getElementById("doc-upload-dropzone");
    const docFileInput = document.getElementById("doc-file-input");
    const docUploadPreview = document.getElementById("doc-upload-preview");
    const docPreviewName = document.getElementById("doc-preview-name");
    const removeDocUploadBtn = document.getElementById("remove-doc-upload-btn");
    const uploadedDocPath = document.getElementById("uploaded-doc-path");
    const docDropzoneText = document.getElementById("doc-dropzone-text");
    const docDropzoneIcon = docUploadDropzone.querySelector(".dropzone-icon");

    docUploadDropzone.addEventListener("click", (e) => {
        if (e.target === docFileInput) return;
        if (e.target !== removeDocUploadBtn && !removeDocUploadBtn.contains(e.target)) {
            docFileInput.click();
        }
    });

    docFileInput.addEventListener("change", (e) => {
        if (e.target.files.length > 0) {
            handleDocUpload(e.target.files[0]);
        }
    });

    docUploadDropzone.addEventListener("dragover", (e) => {
        e.preventDefault();
        docUploadDropzone.classList.add("dragover");
    });

    docUploadDropzone.addEventListener("dragleave", () => {
        docUploadDropzone.classList.remove("dragover");
    });

    docUploadDropzone.addEventListener("drop", (e) => {
        e.preventDefault();
        docUploadDropzone.classList.remove("dragover");
        if (e.dataTransfer.files.length > 0) {
            handleDocUpload(e.dataTransfer.files[0]);
        }
    });

    async function handleDocUpload(file) {
        const formData = new FormData();
        formData.append("file", file);
        
        docDropzoneText.textContent = "Uploading document to studio...";
        
        try {
            const res = await fetch("/api/upload-doc", {
                method: "POST",
                body: formData
            });
            
            if (!res.ok) throw new Error("Upload failed.");
            const data = await res.json();
            
            uploadedDocPath.value = data.filepath;
            
            // Show preview
            docPreviewName.textContent = file.name;
            docDropzoneText.style.display = "none";
            docDropzoneIcon.style.display = "none";
            docUploadPreview.style.display = "flex";
            
            addLogLine(`Uploaded script document successfully: ${file.name}`, "success");
        } catch (err) {
            console.error(err);
            docDropzoneText.textContent = "Upload failed! Try again.";
            addLogLine(`❌ Document upload failed: ${err.message}`, "error");
        }
    }

    removeDocUploadBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        docFileInput.value = "";
        uploadedDocPath.value = "";
        docPreviewName.textContent = "";
        docUploadPreview.style.display = "none";
        docDropzoneText.style.display = "block";
        docDropzoneIcon.style.display = "block";
        docDropzoneText.textContent = "Drag & drop document (.txt or .pdf) or click to browse";
    });

    // 5. Fetch available local background music tracks
    async function loadMusicTracks() {
        try {
            const res = await fetch("/api/music");
            if (!res.ok) throw new Error("Could not contact music registry.");
            const data = await res.json();
            
            data.music_tracks.forEach(track => {
                const opt = document.createElement("option");
                opt.value = track;
                opt.textContent = track.replace(".mp3", "").replace(/_/g, " ");
                musicSelect.appendChild(opt);
            });
        } catch (err) {
            console.error("Failed to load music files:", err);
            addLogLine("System offline: Failed to scan 'music/' subdirectory.", "warning");
        }
    }

    // 6. Persistent Server-Sent Events (SSE) Log listener
    function startLogListener() {
        const eventSource = new EventSource("/api/logs");

        eventSource.onmessage = (event) => {
            const logMsg = event.data;
            
            // Check for custom success payload keyword
            if (logMsg.startsWith("FINISHED_SUCCESS:")) {
                const filename = logMsg.split("FINISHED_SUCCESS:")[1];
                handleCompilationSuccess(filename);
                return;
            }

            // Standard log writing and progress bar mapping
            parseAndWriteLog(logMsg);
        };

        eventSource.onerror = (err) => {
            console.error("SSE stream disconnected. Attempting automatic reconnection...", err);
        };
    }

    // 7. Colorize and format logging messages dynamically
    function addLogLine(text, type = "system") {
        const line = document.createElement("div");
        line.className = `log-line ${type}`;
        line.textContent = text;
        logTerminal.appendChild(line);
        logTerminal.scrollTop = logTerminal.scrollHeight;
    }

    function parseAndWriteLog(message) {
        let type = "system";
        let progress = null;

        // Check if this is a step progress line to update in-place
        if (message.includes("Rendering [Scene") || message.includes("Step")) {
            type = "info";
            // Format: Rendering [Scene 1/5]: Step 1/25 (4%)
            const match = message.match(/Rendering\s+\[Scene\s+(\d+)\/(\d+)\]:\s*Step\s*(\d+)\/(\d+)/i);
            if (match) {
                const s = parseInt(match[1]);
                const total_s = parseInt(match[2]);
                const step = parseInt(match[3]);
                const total_steps = parseInt(match[4]);
                
                // Calculate dynamic progress mapping (between 65% and 85%)
                const sceneFraction = (s - 1 + (step / total_steps)) / total_s;
                progress = 65 + sceneFraction * 20; // 65% to 85%
                
                const lastLine = logTerminal.lastElementChild;
                if (lastLine && lastLine.classList.contains("info") && lastLine.textContent.includes("Rendering [Scene")) {
                    lastLine.textContent = message;
                    if (progress !== null) {
                        updateProgressBar(progress);
                    }
                    return;
                }
            }
        }
        
        // Catch explicit progress updates (e.g., Progress: 45%)
        const progressMatch = message.match(/Progress:\s*(\d+(\.\d+)?)%/i);
        if (progressMatch) {
            type = "info";
            progress = parseInt(progressMatch[1]);
            
            // In-place update for Progress lines to avoid spamming
            const logs = document.querySelectorAll(".log-line");
            const lastLine = logs[logs.length - 1];
            if (lastLine && lastLine.classList.contains("info") && lastLine.textContent.includes("Progress:")) {
                lastLine.textContent = message;
                updateProgressBar(progress);
                return;
            }
        }

        // Dynamic log leveling based on text keywords
        if (message.includes("Phase 1") || message.includes("Phase 2") || message.includes("Phase 3") || message.includes("Phase 4")) {
            type = "info";
            if (message.includes("Phase 1")) progress = 15;
            if (message.includes("Phase 2")) progress = 40;
            if (message.includes("Phase 3")) progress = 65;
            if (message.includes("Phase 4")) progress = 85;
        } else if (message.startsWith("Warning")) {
            type = "warning";
        } else if (message.startsWith("❌") || message.includes("Error") || message.includes("failed")) {
            type = "error";
            progress = 0;
            enableForm();
        } else if (message.startsWith("🎉") || message.includes("SUCCESSFUL")) {
            type = "success";
            progress = 100;
            enableForm();
        }

        addLogLine(message, type);
        if (progress !== null) {
            updateProgressBar(progress);
        }
    }

    function updateProgressBar(percentage) {
        progressBar.style.width = `${percentage}%`;
    }

    // 8. Trigger automated POST compilation requests
    form.addEventListener("submit", async (e) => {
        e.preventDefault();
        
        const mode = document.getElementById("workspace-mode").value;
        
        if (mode === "clipper") {
            const url = document.getElementById("clipper-url").value;
            const selectedIndexes = Array.from(document.querySelectorAll("#clipper-clips-list input[type='checkbox']:checked")).map(cb => cb.value);
            
            if (selectedIndexes.length === 0) return alert("Please select at least one clip to generate!");
            
            const selectedClips = selectedIndexes.map(idx => clipperDiscoveredClips[idx]);
            
            try {
                disableForm();
                updateProgressBar(5);
                addLogLine(`Submitting ${selectedClips.length} clips for Batch Generation...`, "info");
                
                const res = await fetch("/api/clipper/generate", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ 
                        url, 
                        clips: selectedClips,
                        aspect_ratio: document.getElementById("aspect-ratio").value,
                        auto_upload: document.getElementById("auto-upload")?.checked || false
                    })
                });

                if (!res.ok) throw new Error("Server rejected batch clipper request.");
                addLogLine("Task successfully queued for background batch clipping.", "success");
            } catch (err) {
                addLogLine(`❌ Failed to start batch pipeline: ${err.message}`, "error");
                enableForm();
                updateProgressBar(0);
            }
            return;
        }

        let prompt = "";
        let selectedNiche = document.getElementById("niche").value;
        if (mode === "doc") {
            prompt = "Summarize document contents";
            selectedNiche = document.getElementById("doc-niche").value;
        } else if (mode === "promo") {
            prompt = document.getElementById("promo-prompt").value;
        } else {
            prompt = document.getElementById("prompt").value;
        }
            
        const payload = {
            prompt: prompt,
            niche: selectedNiche,
            voice: document.getElementById("voice").value,
            speed: parseFloat(speedInput.value),
            motion_style: document.getElementById("motion-style").value,
            music_file: musicSelect.value || null,
            ducking_db: parseFloat(duckingInput.value),
            highlight_color: colorInput.value,
            font_size: parseInt(fontSizeInput.value),
            mode: mode,
            aspect_ratio: aspectSelect.value,
            product_image: document.getElementById("uploaded-product-path").value || null,
            product_name: document.getElementById("product-name").value || null,
            subject_animation: subjectAnimationSelect.value,
            enable_3d_parallax: enable3dParallaxSelect.value === "true",
            animation_speed: parseFloat(animationSpeedInput.value),
            parallax_intensity: parseFloat(parallaxIntensityInput.value),
            auto_upload: document.getElementById("auto-upload")?.checked || false,
            caption_preset: document.getElementById("caption-preset")?.value || "classic",
            document_path: document.getElementById("uploaded-doc-path")?.value || null
        };

        try {
            // UI locking
            disableForm();
            updateProgressBar(5);
            addLogLine(`Submitting ${mode.toUpperCase()} creative prompt to Local Orchestration Pipeline...`, "info");
            
            // Clear prior states
            outputPlayer.style.display = "none";
            placeholderBox.style.display = "flex";
            metadataBox.style.display = "none";

            const res = await fetch("/api/generate", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            if (!res.ok) {
                const data = await res.json();
                throw new Error(data.detail || "Server rejected queue generation request.");
            }

            addLogLine("Task successfully accepted into background compile queue.", "success");
        } catch (err) {
            addLogLine(`❌ Failed to start pipeline: ${err.message}`, "error");
            enableForm();
            updateProgressBar(0);
        }
    });

    function disableForm() {
        generateBtn.disabled = true;
        generateBtn.classList.add("disabled");
        generateBtn.querySelector(".button-content").textContent = "Rendering Video...";
    }

    function enableForm() {
        generateBtn.disabled = false;
        generateBtn.classList.remove("disabled");
        generateBtn.querySelector(".button-content").textContent = "Compile Video Short";
    }

    // 9. Handle Video Output Rendering Success
    function handleCompilationSuccess(filename) {
        currentVideoFile = filename;
        updateProgressBar(100);
        addLogLine(`🎉 Success! Video file loaded to player: ${filename}`, "success");
        
        // Hide placeholder and activate video player component
        placeholderBox.style.display = "none";
        outputPlayer.src = `/video/${filename}`;
        outputPlayer.style.display = "block";
        outputPlayer.load();
        outputPlayer.play();

        // Populate viral metadata box
        const mode = document.getElementById("workspace-mode").value;
        const rawIdea = mode === "promo" 
            ? document.getElementById("promo-prompt").value 
            : document.getElementById("prompt").value;
        const productName = document.getElementById("product-name").value;
        
        let titleIdea = "";
        let descIdea = "";
        
        if (mode === "promo") {
            titleIdea = `🔥 Introducing ${productName}! #shorts #promo`;
            descIdea = `Check out the incredible new ${productName}! 🛍️✨\n\n${rawIdea}\n\n#productpromotion #localAI #marketing #commercial #shorts`;
        } else if (mode === "doc") {
            const docName = document.getElementById("doc-preview-name").textContent;
            titleIdea = `💡 Summarizing ${docName.replace(/\.[^/.]+$/, "")} #shorts`;
            descIdea = `Here is a quick look and summary of the key facts from ${docName}! 🤯\n\n#doc2video #summarizer #localAI #shorts #viral #fyp`;
        } else {
            const selectedNiche = document.getElementById("niche").value;
            titleIdea = `${selectedNiche === 'Spooky Facts' ? '😱 Creepy Fact: ' : '💡 Did You Know? '} ${rawIdea.split(" ").slice(0, 4).join(" ")}... #shorts`;
            descIdea = `This will blow your mind! 🤯 Here is a quick look at {rawIdea}.\n\n#localAI #${selectedNiche.replace(" ", "")} #shorts #viral #fyp #animation #kokorotts`;
        }
        
        metaTitle.value = titleIdea;
        metaDesc.value = descIdea;
        
        metadataBox.style.display = "block";
        enableForm();
    }

    // Action button events
    downloadBtn.addEventListener("click", () => {
        if (currentVideoFile) {
            window.open(`/video/${currentVideoFile}`, "_blank");
        }
    });

    uploadBtn.addEventListener("click", async () => {
        if (!currentVideoFile) return alert("No video compiled yet.");
        
        const title = metaTitle.value.trim();
        const description = metaDesc.value.trim();
        if (!title) return alert("Please enter a title for the upload.");
        
        uploadBtn.disabled = true;
        const originalText = uploadBtn.textContent;
        uploadBtn.textContent = "⏳ Uploading...";
        
        addLogLine(`Initiating One-Click Auto-Upload for: ${currentVideoFile}...`, "info");
        
        try {
            const res = await fetch("/api/uploader/upload", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    filename: currentVideoFile,
                    title,
                    description
                })
            });
            const data = await res.json();
            
            if (!res.ok) throw new Error(data.detail || "Upload failed");
            
            addLogLine(`✅ Video short published successfully!`, "success");
            alert("Success: Video short successfully processed and published to YouTube!");
        } catch (err) {
            addLogLine(`❌ Manual upload failed: ${err.message}`, "error");
            alert(`Upload failed: ${err.message}`);
        } finally {
            uploadBtn.disabled = false;
            uploadBtn.textContent = originalText;
        }
    });

    // Startups
    loadMusicTracks();
    startLogListener();
});
