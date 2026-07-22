function playAudioFallback(src) {
    var audio = new Audio(src);
    audio.play().catch(function(e) {
        console.log("Audio play failed:", e);
    });
}

function playButtonSound() {
    const audio = new Audio("assets/audio/start_sound.mp3");
    audio.volume = 0.7;
    audio.play().catch(function(error) {
        console.log("Button sound failed:", error);
    });
}

$(document).ready(function () {
    // Core-only mode: keep wake/clap disabled until core Eel wiring is verified.
    // Keep background microphone features OFF by default.
    // When wake word + clap + manual mic all fight for the same mic, Windows may
    // show odd mic behaviour and manual listening can feel stuck/slow. Enable one
    // background listener only after the core mic flow is stable.
    const ENABLE_WAKE_WORD = false;       // Say "Hey Riko" / "Wake up Riko" to activate
    const ENABLE_CLAP_DETECTION = false;  // Single clap = listen, double clap = stop

    // ===============================
    // Futuristic AI HUD (NEW): fake UI telemetry + activity feed + background
    // ===============================
    (function initRikoHudVisuals() {
        try {
            const activityFeedEl = document.getElementById('riko-activity-feed');
            const statListeningMode = document.getElementById('riko-stat-listening-mode');
            const statOllama = document.getElementById('riko-stat-ollama');
            const statLastCommand = document.getElementById('riko-ana-last-command');
            const statTotal = document.getElementById('riko-ana-total-commands');
            const statVoice = document.getElementById('riko-ana-voice-commands');
            const statText = document.getElementById('riko-ana-text-commands');
            const statSuccess = document.getElementById('riko-ana-success-rate');
            const statCurrentMode = document.getElementById('riko-ana-current-mode');

            const lines = [
                'Initializing Rikohood UI...',
                'Scanning modules...',
                'Voice system ready',
                'AI analysis online'
            ];

            function typeWriterFeed() {
                if (!activityFeedEl) return;
                activityFeedEl.innerHTML = '';

                let i = 0;
                let j = 0;
                let current = null;

                const interval = setInterval(() => {
                    if (i >= lines.length) {
                        clearInterval(interval);
                        return;
                    }

                    if (!current) {
                        current = document.createElement('div');
                        current.className = 'riko-activity-line';
                        current.textContent = '';
                        activityFeedEl.appendChild(current);
                    }

                    const target = lines[i];
                    if (j < target.length) {
                        current.textContent += target.charAt(j);
                        j++;
                    } else {
                        i++;
                        j = 0;
                        current = null;
                        if (activityFeedEl.children.length > 0) {
                            activityFeedEl.scrollTop = activityFeedEl.scrollHeight;
                        }
                    }
                }, 22);
            }

            function startFakeStatsLoop() {
                let listeningActive = false;
                let total = Number(statTotal?.textContent || 1243);
                let voice = Number(statVoice?.textContent || 612);
                let text = Number(statText?.textContent || 631);
                let success = Number(String(statSuccess?.textContent || '98.4%').replace('%', ''));

                const possibleLast = [
                    '"Stand by..."',
                    '"System check complete"',
                    '"Routing command to Ollama"',
                    '"Voice pipeline stable"',
                    '"Memory core synced"'
                ];

                function tick() {
                    listeningActive = !listeningActive;

                    if (statListeningMode) statListeningMode.textContent = listeningActive ? 'Active' : 'Standby';
                    if (statOllama) statOllama.textContent = listeningActive ? 'Connected' : 'Checking';
                    if (statCurrentMode) statCurrentMode.textContent = listeningActive ? 'Live Analysis' : 'Core Listening';

                    if (Math.random() < 0.35) {
                        total += 1;
                        if (Math.random() < 0.55) voice += 1; else text += 1;
                        success = Math.max(90, Math.min(100, success + (Math.random() - 0.5) * 0.4));

                        if (statTotal) statTotal.textContent = String(total);
                        if (statVoice) statVoice.textContent = String(voice);
                        if (statText) statText.textContent = String(text);
                        if (statSuccess) statSuccess.textContent = success.toFixed(1) + '%';
                    }

                    if (statLastCommand) {
                        statLastCommand.textContent = possibleLast[Math.floor(Math.random() * possibleLast.length)];
                    }
                }

                setTimeout(() => {
                    tick();
                    setInterval(tick, 4200);
                }, 2500);
            }

            function startNeuralBg() {
                const canvas = document.getElementById('riko-neural-bg');
                if (!canvas) return;
                const ctx = canvas.getContext('2d');
                if (!ctx) return;

                let running = true;
                document.addEventListener('visibilitychange', () => {
                    running = !document.hidden;
                });

                function resize() {
                    const rect = canvas.getBoundingClientRect();
                    const dpr = Math.min(window.devicePixelRatio || 1, 2);
                    canvas.width = Math.floor(rect.width * dpr);
                    canvas.height = Math.floor(rect.height * dpr);
                    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
                }

                resize();
                window.addEventListener('resize', resize);

                const nodesCount = 38;
                let nodes = [];

                function initNodes() {
                    const w = canvas.getBoundingClientRect().width;
                    const h = canvas.getBoundingClientRect().height;
                    nodes = new Array(nodesCount).fill(0).map(() => ({
                        x: Math.random() * w,
                        y: Math.random() * h,
                        vx: (Math.random() - 0.5) * 0.35,
                        vy: (Math.random() - 0.5) * 0.35
                    }));
                }

                initNodes();

                const connectionDist = 120;

                function frame() {
                    if (!running) {
                        requestAnimationFrame(frame);
                        return;
                    }

                    const w = canvas.getBoundingClientRect().width;
                    const h = canvas.getBoundingClientRect().height;
                    ctx.clearRect(0, 0, w, h);

                    ctx.save();
                    ctx.globalAlpha = 0.25;
                    ctx.strokeStyle = 'rgba(0,255,213,0.18)';
                    const step = 36;
                    for (let x = 0; x <= w; x += step) {
                        ctx.beginPath();
                        ctx.moveTo(x, 0);
                        ctx.lineTo(x, h);
                        ctx.stroke();
                    }
                    for (let y = 0; y <= h; y += step) {
                        ctx.beginPath();
                        ctx.moveTo(0, y);
                        ctx.lineTo(w, y);
                        ctx.stroke();
                    }
                    ctx.restore();

                    for (const n of nodes) {
                        n.x += n.vx;
                        n.y += n.vy;
                        if (n.x < 0 || n.x > w) n.vx *= -1;
                        if (n.y < 0 || n.y > h) n.vy *= -1;
                    }

                    for (let i = 0; i < nodes.length; i++) {
                        for (let k = i + 1; k < nodes.length; k++) {
                            const a = nodes[i];
                            const b = nodes[k];
                            const dx = a.x - b.x;
                            const dy = a.y - b.y;
                            const dist = Math.sqrt(dx * dx + dy * dy);
                            if (dist < connectionDist) {
                                const alpha = (1 - dist / connectionDist) * 0.26;
                                ctx.strokeStyle = `rgba(0, 255, 213, ${alpha})`;
                                ctx.lineWidth = 1;
                                ctx.beginPath();
                                ctx.moveTo(a.x, a.y);
                                ctx.lineTo(b.x, b.y);
                                ctx.stroke();
                            }
                        }
                    }

                    for (const n of nodes) {
                        ctx.fillStyle = 'rgba(111,124,255,0.85)';
                        ctx.beginPath();
                        ctx.arc(n.x, n.y, 2.2, 0, Math.PI * 2);
                        ctx.fill();

                        ctx.fillStyle = 'rgba(0,255,213,0.65)';
                        ctx.beginPath();
                        ctx.arc(n.x, n.y, 1.2, 0, Math.PI * 2);
                        ctx.fill();
                    }

                    requestAnimationFrame(frame);
                }

                requestAnimationFrame(frame);
            }

    function updateMonitoringPanel(stats) {
                try {
                    if (!stats || !stats.ok) return;

                    const cpuEl = document.getElementById('cpuValue');
                    const ramEl = document.getElementById('ramValue');
                    const diskEl = document.getElementById('diskValue');
                    const batteryEl = document.getElementById('batteryValue');
                    const networkStatusEl = document.getElementById('networkStatus');
                    const uploadEl = document.getElementById('uploadSpeed');
                    const downloadEl = document.getElementById('downloadSpeed');

                    const aiStateEl = document.getElementById('aiState');
                    const wakeWordEl = document.getElementById('wakeWordState');
                    const lastCommandEl = document.getElementById('lastCommand');
                    const safetyStateEl = document.getElementById('safetyState');
                    const processListEl = document.getElementById('processList');

                    if (cpuEl && stats.cpu) {
                        cpuEl.textContent = Math.round(stats.cpu.percent) + '%';
                        cpuEl.classList.remove('riko-hud-warn-battery','riko-hud-warn-ram','riko-hud-warn-cpu','riko-hud-warn-disk');
                        if (stats.cpu.percent >= 90) cpuEl.classList.add('riko-hud-warn-cpu');
                    }
                    if (ramEl && stats.memory) {
                        ramEl.textContent = Math.round(stats.memory.percent) + '%';
                        ramEl.classList.remove('riko-hud-warn-battery','riko-hud-warn-ram','riko-hud-warn-cpu','riko-hud-warn-disk');
                        if (stats.memory.percent >= 85) ramEl.classList.add('riko-hud-warn-ram');
                    }
                    if (diskEl && stats.disk) {
                        diskEl.textContent = Math.round(stats.disk.percent) + '%';
                        diskEl.classList.remove('riko-hud-warn-battery','riko-hud-warn-ram','riko-hud-warn-cpu','riko-hud-warn-disk');
                        if (stats.disk.percent >= 90) diskEl.classList.add('riko-hud-warn-disk');
                    }
                    if (batteryEl && stats.battery) {
                        if (stats.battery.available) {
                            const p = stats.battery.percent;
                            const plug = stats.battery.plugged ? 'Charging' : 'Battery';
                            batteryEl.textContent = p + '% ' + plug;
                            batteryEl.classList.remove('riko-hud-warn-battery','riko-hud-warn-ram','riko-hud-warn-cpu','riko-hud-warn-disk');
                            if (p < 10) batteryEl.classList.add('riko-hud-warn-battery-crit');
                            else if (p < 20) batteryEl.classList.add('riko-hud-warn-battery');
                        } else {
                            batteryEl.textContent = 'N/A';
                        }
                    }

                    if (networkStatusEl && stats.network) {
                        networkStatusEl.textContent = stats.network.connected ? 'Connected' : 'Disconnected';
                        if (uploadEl) uploadEl.textContent = stats.network.upload_speed || '—';
                        if (downloadEl) downloadEl.textContent = stats.network.download_speed || '—';
                    }

                    if (aiStateEl && stats.ai_status) aiStateEl.textContent = stats.ai_status.state || 'Idle';
                    if (wakeWordEl && stats.ai_status) wakeWordEl.textContent = stats.ai_status.wake_word || 'Inactive';
                    if (lastCommandEl && stats.ai_status) lastCommandEl.textContent = stats.ai_status.last_command || '—';
                    if (safetyStateEl && stats.safety) {
                        const safe = stats.safety.safe_mode;
                        safetyStateEl.textContent = safe ? 'Safe' : 'Unsafe';
                    }

                    if (processListEl && Array.isArray(stats.processes)) {
                        const top = stats.processes.slice(0,5);
                        processListEl.innerHTML = top.map((p) => {
                            const mem = p.memory !== undefined ? p.memory : '--';
                            return `
                              <div class="riko-activity-line" title="${(p.name||'').toString()}">
                                <span style="color: rgba(0,255,213,0.9); font-weight:800;">${(p.name||'unknown')}</span>
                                <span style="float:right; color: rgba(255,255,255,0.78);">CPU ${p.cpu}% • RAM ${mem} MB</span>
                              </div>
                            `;
                        }).join('');
                    }
                } catch (e) {
                    console.log('[HUD] updateMonitoringPanel failed:', e);
                }
            }

            function startLiveSystemStats() {
                // Eel bridge: get_system_stats() exposed by backend/main.py
                async function updateStats() {
                    try {
                        if (typeof eel === 'undefined' || !eel.get_system_stats) return;
                        eel.get_system_stats()(function(stats) {
                            updateMonitoringPanel(stats);
                        });
                    } catch (e) {
                        console.log('[HUD] live system stats failed:', e);
                    }
                }

                updateStats();
                // 2s is plenty for a decorative HUD and halves the eel call
                // overhead compared to polling every 1s.
                setInterval(updateStats, 2000);
            }


            typeWriterFeed();
            startFakeStatsLoop();
            startNeuralBg();
            startLiveSystemStats();
        } catch (e) {
            console.log('[HUD] init failed:', e);
        }
    })();

    // Open/close conversation sidebar UX: when user focuses/clicks main chat input, open it.
    // Actual conversation logic lives in conversations.js.

    const openBtnEl = document.getElementById('chatbox');

    const imageUploadBtn = document.getElementById("imageUploadBtn");
    const imageUploadInput = document.getElementById("imageUploadInput");

    const imagePreviewCard = document.getElementById("imagePreviewCard");
    const imagePreviewThumb = document.getElementById("imagePreviewThumb");
    const imagePreviewName = document.getElementById("imagePreviewName");
    const removeImageBtn = document.getElementById("removeImageBtn");

    // Holds full data URL: data:image/jpeg;base64,...
    window.selectedImageBase64 = null;

    async function fileToCompressedDataUrl(file) {
        // Simple compression guard: if too large, resize via canvas.
        // Keep it deterministic and only for images we can decode.
        const MAX_BYTES = 3.5 * 1024 * 1024;
        const canResize = file.size > MAX_BYTES;

        const readAsDataURL = (f) => new Promise((resolve, reject) => {
            const r = new FileReader();
            r.onload = () => resolve(r.result);
            r.onerror = reject;
            r.readAsDataURL(f);
        });

        const originalDataUrl = await readAsDataURL(file);
        if (!canResize) return originalDataUrl;

        // Resize using Image + canvas
        const img = new Image();
        img.src = originalDataUrl;
        await new Promise((resolve, reject) => {
            img.onload = resolve;
            img.onerror = reject;
        });

        const MAX_W = 1280;
        const MAX_H = 1280;
        let w = img.width;
        let h = img.height;
        if (w > MAX_W) {
            h = Math.round((h * MAX_W) / w);
            w = MAX_W;
        }
        if (h > MAX_H) {
            w = Math.round((w * MAX_H) / h);
            h = MAX_H;
        }

        const canvas = document.createElement('canvas');
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(img, 0, 0, w, h);

        // JPEG quality tradeoff
        const resized = canvas.toDataURL('image/jpeg', 0.72);
        return resized;
    }

    function showImagePreview(dataUrl, file) {
        window.selectedImageBase64 = dataUrl;
        if (imagePreviewThumb) imagePreviewThumb.src = dataUrl;
        if (imagePreviewName) imagePreviewName.textContent = file?.name || "image";
        if (imagePreviewCard) imagePreviewCard.hidden = false;
    }

    function clearImagePreview() {
        window.selectedImageBase64 = null;
        if (imagePreviewCard) imagePreviewCard.hidden = true;
        if (imagePreviewThumb) imagePreviewThumb.src = "";
        if (imagePreviewName) imagePreviewName.textContent = "";
    }

    if (imageUploadBtn && imageUploadInput) {
        imageUploadBtn.addEventListener("click", () => {
            console.log("[IMAGE_UPLOAD_CLICK]");
            imageUploadInput.click();
        });

        imageUploadInput.addEventListener("change", async (e) => {
            const file = e.target.files && e.target.files[0];
            if (!file) return;

            console.log("[IMAGE_SELECTED]", file.name, file.type, file.size);

            if (!file.type || !file.type.startsWith("image/")) {
                console.warn("[IMAGE_UPLOAD_WARNING] File is not an image");
                alert("Please select an image file.");
                clearImagePreview();
                imageUploadInput.value = "";
                return;
            }

            try {
                const dataUrl = await fileToCompressedDataUrl(file);
                // Ensure data URL format
                const normalized = dataUrl.startsWith("data:image") ? dataUrl : `data:image/jpeg;base64,${dataUrl}`;

                console.log("[IMAGE_BASE64_READY]", normalized.length);
                showImagePreview(normalized, file);

            } catch (err) {
                console.warn("[IMAGE_UPLOAD_FAILED]", err);
                alert("Could not read/resize the selected image.");
                clearImagePreview();
            }
        });
    } else {
        console.warn("[IMAGE_UPLOAD_UI_MISSING] Button or input not found");
    }

    if (removeImageBtn) {
        removeImageBtn.addEventListener("click", () => {
            clearImagePreview();
            // allow re-select the same file
            if (imageUploadInput) imageUploadInput.value = "";
        });
    }

    if (openBtnEl) {

        openBtnEl.addEventListener('focus', () => {
            if (window.RikoConversations && window.RikoConversations.addUserMessage) {
                try {
                    window.dispatchEvent(new Event('riko:chatboxFocus'));
                } catch (e) {}
            }
        }, { passive: true });

        openBtnEl.addEventListener('click', () => {
            try {
                window.dispatchEvent(new Event('riko:chatboxFocus'));
            } catch (e) {}
        }, { passive: true });
    }

    if (typeof eel !== "undefined") {
        eel.playAssistantSound();
    } else {
            playAudioFallback("assets/audio/Hi-Tech Intro.mp3");
    }

    $('.text').textillate({
        loop: true,
        speed: 1500,
        sync: true,
        in: {
            effect: "bounceIn",
        },
        out: {
            effect: "bounceOut",
        }
    });

    $(".siri-message").textillate({
        loop: false,
        sync: false,
        in: {
            effect: "fadeInUp",
        },
        out: {
            effect: "fadeOutUp",
        },
    });

    window.siriWave = new SiriWave({
        container: document.getElementById("siri-container"),
        width: 940,
        style: "ios9",
        amplitude: "1",
        speed: "0.30",
        height: 200,
        autostart: true,
        waveColor: "#ff0000",
        waveOffset: 0,
        rippleEffect: true,
        rippleColor: "#ffffff",
    });

    console.log("main.js loaded");

    // Central click sound handler (prevents missing sounds)
    $("button, .clickable, #CrossBtn").off('click.rikoSound').on('click.rikoSound', function(){
        const $btn = $(this);
        if ($btn.data('riko-sound-fired')) return;
        $btn.data('riko-sound-fired', true);
        setTimeout(() => $btn.removeData('riko-sound-fired'), 250);
        playButtonSound();
    });

    function syncButtonsForTyping() {
        var val = ($("#chatbox").val() || "").trim();
        if (val.length > 0) {
            $("#MicBtn").attr("hidden", true);
            $("#ChatBtn").attr("hidden", true);
            $("#SettingBtn").attr("hidden", true);
            $("#SendBtn").attr("hidden", false);
        } else {
            $("#MicBtn").attr("hidden", false);
            $("#ChatBtn").attr("hidden", false);
            $("#SettingBtn").attr("hidden", false);
            $("#SendBtn").attr("hidden", true);
        }
    }


    $("#chatbox").on('input', function () {
        syncButtonsForTyping();
    });

    function showSiriWave() {
        $("#Oval").attr("hidden", true);
        $("#siriWave").attr("hidden", false);
        try {
            if (window.siriWave && typeof window.siriWave.start === "function") {
                window.siriWave.start();
            }
        } catch (e) {
            console.log("SiriWave start failed:", e);
        }
    }

    function clearResponseCard() {
        try {
            if (typeof window.ClearResponse === "function") {
                window.ClearResponse();
                return;
            }
            const box = document.getElementById('riko-response-card');
            const msg = document.getElementById('riko-response-text');
            if (msg) msg.textContent = '';
            if (box) box.hidden = true;
        } catch (e) {}
    }

    function setListeningUi(active, statusText) {
        window.isListening = !!active;
        ["MicBtn", "RetryBtn"].forEach(function(id) {
            const el = document.getElementById(id);
            if (el) el.disabled = !!active;
        });
        try {
            if (typeof window.DisplayStatus === "function" && statusText) {
                window.DisplayStatus(statusText);
            }
        } catch (e) {}
    }

    function finishListening(result) {
        const errorText = result && result.success === false && result.error ? String(result.error) : "";
        setListeningUi(false, errorText || "Ready");
        if (errorText) {
            setTimeout(function () {
                if (!window.isListening && typeof window.DisplayStatus === "function") {
                    window.DisplayStatus("Ready");
                }
            }, 2500);
        }
    }

    function sendCurrentText() {
        var query = ($("#chatbox").val() || "").trim();
        const prompt = query || "What is in this image?";

        if (!query && !window.selectedImageBase64) return;

        // If user typed text but there is no image, keep legacy flow below.
        if (!window.selectedImageBase64) {
            // preserve old behavior: only send when there is text
            if (query.length === 0) return;
        }



        clearResponseCard();
        showSiriWave();
        if (typeof window.DisplayStatus === "function") window.DisplayStatus("Thinking...");

        try {
            if (window.RikoConversations && window.RikoConversations.addUserMessage) {
                window.RikoConversations.addUserMessage(query);
            }
        } catch (e) {}

        if (typeof eel !== "undefined") {
            const selectedImage = window.selectedImageBase64;

            if (selectedImage) {
                console.log("[IMAGE_ANALYSIS_CALL]");
                if (typeof window.DisplayStatus === "function") window.DisplayStatus("Analyzing image...");

                eel.analyze_uploaded_image(selectedImage, prompt)(function(answer) {
                    console.log("[IMAGE_ANALYSIS_RESPONSE]", answer);

                    // clear preview after successful analysis
                    window.selectedImageBase64 = null;
                    if (imagePreviewCard) imagePreviewCard.hidden = true;
                    if (imagePreviewThumb) imagePreviewThumb.src = "";
                    if (imagePreviewName) imagePreviewName.textContent = "";
                    if (imageUploadInput) imageUploadInput.value = "";

                    // Keep existing response flow via eel.DisplayMessage(answer)
                });

                // clear input UI
                $("#chatbox").val("");
                syncButtonsForTyping();
                return;
            }

            console.log("Calling eel.process_text_command:", query);
            const convId = window.RikoConversations && window.RikoConversations.getActiveConversation
                ? (window.RikoConversations.getActiveConversation()?.id || null)
                : null;
            // Pass activeConversationId into backend so it can continue the right SQLite chat.
            eel.process_text_command(query, convId);

        } else {
            playAudioFallback("assets/audio/start_sound.mp3");
        }

        $("#chatbox").val("");
        syncButtonsForTyping();
    }

    $("#SendBtn").click(function () {
        console.log("Send button clicked");
        sendCurrentText();
    });

    $("#chatbox").on('keydown', function(e) {
        if (e.key === 'Enter') {
            e.preventDefault();
            sendCurrentText();
        }
    });

    $("#chatbox").on('keyup input', function () {
        syncButtonsForTyping();
    });

    // Prevent multiple concurrent listening loops
    window.isListening = false;

    $("#MicBtn").click(function () {
        console.log("Mic button clicked");
        console.log("Calling eel.takeAllCommands");

        if (window.isListening) {
            console.log("Listening is already active");
            if (typeof window.DisplayStatus === "function") window.DisplayStatus("Already listening...");
            return;
        }

        clearResponseCard();
        setListeningUi(true, "I'm listening...");
        showSiriWave();

        if (typeof eel !== "undefined") {
            eel.takeAllCommands()(function(result){
                finishListening(result);
            });
        } else {
            playAudioFallback("assets/audio/start_sound.mp3");
            setListeningUi(false, "Ready");
        }

        setTimeout(() => {
            if (window.isListening) setListeningUi(false, "Ready");
        }, 60000);
    });

    $("#CrossBtn").click(function () {
        $("#siriWave").attr("hidden", true);
        $("#Oval").attr("hidden", false);
        if (typeof ShowHood === "function") {
            ShowHood();
        } else {
            $("#siriWave").attr("hidden", true);
            $("#Oval").attr("hidden", false);
        }
    });

    $("#RetryBtn").click(function () {
        if (window.isListening) {
            console.log("Listening is already active");
            if (typeof window.DisplayStatus === "function") window.DisplayStatus("Already listening...");
            return;
        }

        clearResponseCard();
        setListeningUi(true, "I'm listening...");
        showSiriWave();

        if (typeof eel !== "undefined") {
            eel.takeAllCommands()(function (result) {
                finishListening(result);
            });
        } else {
            playAudioFallback("assets/audio/start_sound.mp3");
            setListeningUi(false, "Ready");
        }

        setTimeout(() => {
            if (window.isListening) setListeningUi(false, "Ready");
        }, 60000);
    });

    // Core-only mode: wake word / clap are disabled unless flags are enabled.
    if (typeof eel !== "undefined") {
        if (ENABLE_WAKE_WORD) {
            console.log("[main.js] Enabling wake word mode");
            eel.start_wakeword_mode();
        }
        if (ENABLE_CLAP_DETECTION) {
            console.log("[main.js] Enabling clap detection mode");
            eel.start_clap_mode();
        }
    }

    // Shutdown when UI closes
    window.addEventListener("beforeunload", function () {
        try {
            if (typeof eel !== "undefined") {
                eel.stop_clap_mode();
                eel.stop_wakeword_mode();
                eel.shutdown_assistant();
            }
        } catch (e) {
            console.log("Shutdown call failed:", e);
        }
    });
});

