$(document).ready(function () {
    // Display Speak Message

    function ShowThinking() {
        try {
            const box = document.getElementById('riko-response-card');
            if (box) box.hidden = false;

            // ensure card content sits below Siri wave
            const siriWaveEl = document.getElementById('siriWave');
            if (box && siriWaveEl) box.style.marginTop = '14px';

            const el = document.getElementById('riko-thinking');
            if (el) el.hidden = false;

            const dots = document.getElementById('riko-thinking-dots');
            if (dots) dots.textContent = '...';

            // Ensure message is cleared while thinking
            const msg = document.getElementById('riko-response-text');
            if (msg) msg.textContent = '';

            // restart dots animation
            if (window.__rikoThinkingTimer) clearInterval(window.__rikoThinkingTimer);
            let i = 0;
            window.__rikoThinkingTimer = setInterval(() => {
                const dotsEl = document.getElementById('riko-thinking-dots');
                if (!dotsEl || document.getElementById('riko-thinking')?.hidden) return;
                i = (i % 3) + 1; // 1..3
                dotsEl.textContent = '.'.repeat(i);
            }, 450);

        } catch (e) {}
    }

    function HideThinking() {
        try {
            const el = document.getElementById('riko-thinking');
            if (el) el.hidden = true;

            if (window.__rikoThinkingTimer) {
                clearInterval(window.__rikoThinkingTimer);
                window.__rikoThinkingTimer = null;
            }
        } catch (e) {}
    }

    function DisplayMessage(message) {
        try {
            // Keep conversation persistence (if conversations.js listens)
            window.dispatchEvent(new CustomEvent('riko:assistantMessage', { detail: { message: message }}));
        } catch (e) {}

        try {
            // Modern card rendering
            const box = document.getElementById('riko-response-card');
            if (box) box.hidden = false;

            HideThinking();

            const el = document.getElementById('riko-response-text');
            if (el) {
                el.textContent = message || '';
                box.classList.remove('riko-fade-in');
                // force reflow for restart animation
                void box.offsetWidth;
                box.classList.add('riko-fade-in');
            }

            // IMPORTANT: DisplayMessage must NOT write to .siri-message
        } catch (e) {
            // No fallback to .siri-message: final answers must only be in the white card
        }
    }

    function ClearResponse() {
        try {
            const box = document.getElementById('riko-response-card');
            const msg = document.getElementById('riko-response-text');
            const thinking = document.getElementById('riko-thinking');
            if (msg) msg.textContent = '';
            if (thinking) thinking.hidden = true;
            if (box) box.hidden = true;
        } catch (e) {}
    }

    function RikoMicDone() {
        try {
            window.isListening = false;
            const mic = document.getElementById('MicBtn');
            const retry = document.getElementById('RetryBtn');
            if (mic) mic.disabled = false;
            if (retry) retry.disabled = false;
        } catch (e) {}
    }

    function DisplayStatus(message) {
        try {
            const el = document.querySelector('.siri-message');
            if (el) {
                el.textContent = message || '';
            }
        } catch (e) {}
    }

    function ShowHood() {
        $("#Oval").attr("hidden", false);
        $("#siriWave").attr("hidden", true);
        try {
            if (window.siriWave) {
                window.siriWave.stop();
            }
        } catch (e) {}
    }

    function ShowSiriWave() {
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


    // Attach to window (globally available)
    window.ShowThinking = ShowThinking;
    window.HideThinking = HideThinking;
    window.DisplayMessage = DisplayMessage;
    window.DisplayStatus = DisplayStatus;
    window.ClearResponse = ClearResponse;
    window.RikoMicDone = RikoMicDone;
    window.ShowHood = ShowHood;
    window.ShowSiriWave = ShowSiriWave;

    // Expose functions to Python (only if eel is loaded)
    if (window.eel && typeof window.eel.expose === 'function') {
        eel.expose(ShowThinking);
        eel.expose(HideThinking);
        eel.expose(DisplayMessage);
        eel.expose(DisplayStatus);
        eel.expose(ClearResponse);
        eel.expose(RikoMicDone);
        eel.expose(ShowHood);
        eel.expose(ShowSiriWave);
    }
});


