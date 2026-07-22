(() => {
  const STORAGE_KEY = "riko_conversations_v1";

  /** @type {Array<{id:string,title:string,updatedAt:string,createdAt?:string,messages?:Array<{role:'user'|'assistant',content:string,at:string}>}>>} */
  let state = {
    conversations: [],
    activeConversationId: null,
  };

  let els = null;
  let renderScheduled = false;

  function safeParse(json, fallback) {
    try {
      return JSON.parse(json);
    } catch {
      return fallback;
    }
  }

  function formatDateTime(iso) {
    try {
      const d = new Date(iso);
      return d.toLocaleString([], {
        year: "numeric",
        month: "short",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return "";
    }
  }

  function persistUi() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ activeConversationId: state.activeConversationId }));
    } catch (e) {}
  }

  function loadUi() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return;
      const parsed = safeParse(raw, null);
      if (parsed && parsed.activeConversationId) {
        state.activeConversationId = parsed.activeConversationId;
      }
    } catch (e) {}
  }

  function ensureEls() {
    if (els) return els;

    const sidebar = document.getElementById("riko-sidebar");
    els = {
      sidebar,
      backdrop: document.getElementById("riko-sidebar-backdrop"),
      list: document.getElementById("riko-conv-list"),
      search: document.getElementById("riko-conv-search"),
      newBtn: document.getElementById("riko-new-chat"),
      continueBtn: document.getElementById("riko-continue-last-chat"),
      closeBtn: document.getElementById("riko-close-sidebar"),
      transcript: document.getElementById("riko-transcript"),
      transcriptEmpty: document.getElementById("riko-transcript-empty"),
      input: document.getElementById("chatbox"),
      openState: "riko_sidebar_open_v1",
    };

    return els;
  }

  function openSidebar() {
    const e = ensureEls();
    if (!e.sidebar) return;
    e.sidebar.classList.add("is-open");
    if (e.backdrop) e.backdrop.classList.add("is-open");
    localStorage.setItem(e.openState, "1");
  }

  function closeSidebar() {
    const e = ensureEls();
    if (!e.sidebar) return;
    e.sidebar.classList.remove("is-open");
    if (e.backdrop) e.backdrop.classList.remove("is-open");
    localStorage.setItem(e.openState, "0");
  }

  function getConversationsSorted() {
    return [...state.conversations].sort((a, b) => {
      const au = new Date(a.updatedAt || a.createdAt || 0).getTime();
      const bu = new Date(b.updatedAt || b.createdAt || 0).getTime();
      return bu - au;
    });
  }

  function getActiveConversation() {
    return state.conversations.find((c) => c.id === state.activeConversationId) || null;
  }

  function scheduleRender() {
    if (renderScheduled) return;
    renderScheduled = true;
    requestAnimationFrame(() => {
      renderScheduled = false;
      renderConversationList();
    });
  }

  function renderActiveTranscript() {
    const e = ensureEls();
    if (!e.transcript) return;

    const c = getActiveConversation();
    const msgs = c?.messages || [];

    if (msgs.length === 0) {
      if (e.transcriptEmpty) e.transcriptEmpty.hidden = false;
      e.transcript.innerHTML = "";
      return;
    }

    if (e.transcriptEmpty) e.transcriptEmpty.hidden = true;

    const frag = document.createDocumentFragment();
    for (const m of msgs) {
      const bubble = document.createElement("div");
      bubble.className = "riko-msg " + (m.role === "user" ? "riko-msg-user" : "riko-msg-assistant");

      const meta = document.createElement("div");
      meta.className = "riko-msg-meta";
      meta.textContent = (m.role === "user" ? "🧑 You" : "🤖 Assistant");

      const content = document.createElement("div");
      content.className = "riko-msg-content";
      content.textContent = m.content;

      bubble.appendChild(meta);
      bubble.appendChild(content);
      frag.appendChild(bubble);
    }

    e.transcript.replaceChildren(frag);

    const scroller = e.transcript.closest(".riko-transcript-scroll") || e.transcript;
    scroller.scrollTo({ top: scroller.scrollHeight, behavior: "smooth" });
  }

  function renderConversationList() {
    const e = ensureEls();
    if (!e.list) return;

    const q = (e.search?.value || "").trim().toLowerCase();
    const sorted = getConversationsSorted();

    const filtered = q
      ? sorted.filter((c) => {
          const hay = `${c.title || ""} ${c.updatedAt || ""}`.toLowerCase();
          return hay.includes(q);
        })
      : sorted;

    const frag = document.createDocumentFragment();

    if (filtered.length === 0) {
      const empty = document.createElement("div");
      empty.className = "riko-empty";
      empty.textContent = q ? "No matches" : "No conversations yet";
      frag.appendChild(empty);
    }

    for (const c of filtered) {
      const li = document.createElement("button");
      li.type = "button";
      li.className = "riko-conv-item" + (c.id === state.activeConversationId ? " is-active" : "");
      li.setAttribute("data-id", c.id);

      const icon = document.createElement("div");
      icon.className = "riko-conv-icon";
      icon.textContent = "💬";

      const body = document.createElement("div");
      body.className = "riko-conv-body";

      const top = document.createElement("div");
      top.className = "riko-conv-top";

      const title = document.createElement("div");
      title.className = "riko-conv-title";
      title.textContent = c.title || "New chat";

      const date = document.createElement("div");
      date.className = "riko-conv-date";
      date.textContent = c.updatedAt ? formatDateTime(c.updatedAt) : formatDateTime(c.createdAt || "");

      top.appendChild(title);
      top.appendChild(date);

      const preview = document.createElement("div");
      preview.className = "riko-conv-preview";
      const last = c.messages?.[c.messages.length - 1]?.content || "";
      preview.textContent = last
        ? last.length > 54
          ? last.slice(0, 53) + "…"
          : last
        : "Start typing to create a chat.";

      body.appendChild(top);
      body.appendChild(preview);

      li.appendChild(icon);
      li.appendChild(body);

      li.addEventListener("click", () => setActiveConversation(c.id));
      frag.appendChild(li);
    }

    e.list.replaceChildren(frag);
  }

  function eelCall(name, ...args) {
    return new Promise((resolve) => {
      try {
        if (typeof eel === "undefined" || !eel[name]) return resolve(null);
        eel[name](...args)(function (res) {
          resolve(res);
        });
      } catch (e) {
        resolve(null);
      }
    });
  }

  async function refreshChatList(keepActive = true) {
    if (typeof eel === "undefined") return;

    const list = await eelCall("get_chat_list");
    if (!Array.isArray(list)) return;

    // Preserve active if requested
    const activeId = keepActive ? state.activeConversationId : null;

    state.conversations = list.map((x) => ({
      id: x.id,
      title: x.title,
      createdAt: x.createdAt,
      updatedAt: x.updatedAt || x.updatedAt,
      messages: [], // loaded on demand
    }));

    if (activeId && state.conversations.some((c) => c.id === activeId)) {
      state.activeConversationId = activeId;
    }

    scheduleRender();
  }

  async function loadMessagesForConversation(chatId) {
    if (!chatId) return;
    const data = await eelCall("load_chat", chatId);
    if (!data || !data.id) return;

    // Merge into state
    const existing = state.conversations.find((c) => c.id === chatId);
    const messages = Array.isArray(data.messages) ? data.messages : [];

    if (existing) {
      existing.title = data.title || existing.title;
      existing.updatedAt = data.updatedAt || existing.updatedAt;
      existing.messages = messages;
    } else {
      state.conversations.push({
        id: data.id,
        title: data.title || "New chat",
        createdAt: data.createdAt,
        updatedAt: data.updatedAt,
        messages,
      });
    }

    renderActiveTranscript();
    scheduleRender();
  }

  async function setActiveConversation(chatId) {
    state.activeConversationId = chatId;
    persistUi();

    scheduleRender();
    await loadMessagesForConversation(chatId);
  }

  async function createNewConversation() {
    const convId = await eelCall("create_new_chat");
    if (!convId) return;

    // refresh list and activate
    await refreshChatList(false);
    state.activeConversationId = convId;
    persistUi();
    await loadMessagesForConversation(convId);

    if (els?.input) setTimeout(() => els.input.focus(), 0);
  }

  async function continueLastChat() {
    const last = await eelCall("get_last_chat");
    if (!last) {
      await createNewConversation();
      return;
    }
    await refreshChatList(true);
    state.activeConversationId = last;
    persistUi();
    await loadMessagesForConversation(last);
    if (els?.input) setTimeout(() => els.input.focus(), 0);
  }

  function wireUI() {
    const e = ensureEls();

    const chatBtn = document.getElementById("ChatBtn");
    if (chatBtn) {
      chatBtn.addEventListener("click", () => openSidebar(), { passive: true });
      chatBtn.addEventListener("focus", () => openSidebar(), { passive: true });
    }

    if (e.backdrop) e.backdrop.addEventListener("click", () => closeSidebar());
    if (e.closeBtn) {
      e.closeBtn.addEventListener("click", (ev) => {
        ev.preventDefault();
        closeSidebar();
      });
    }

    if (e.newBtn) {
      e.newBtn.addEventListener("click", () => createNewConversation());
    }

    if (e.continueBtn) {
      e.continueBtn.addEventListener("click", () => continueLastChat());
    }

    if (e.search) {
      let t = null;
      e.search.addEventListener("input", () => {
        clearTimeout(t);
        t = setTimeout(() => scheduleRender(), 120);
      });
    }

    const open = localStorage.getItem(e.openState) === "1";
    if (open) openSidebar();

    // initial
    if (state.activeConversationId) {
      loadMessagesForConversation(state.activeConversationId);
    } else {
      // try continue last chat on init
      continueLastChat();
    }
  }

  function init() {
    loadUi();
    wireUI();

    // backend-driven list
    refreshChatList(true).then(() => {
      // load active if known
      if (state.activeConversationId) loadMessagesForConversation(state.activeConversationId);
    });

    // When assistant replies, reload messages for active chat so transcript stays synced
    window.addEventListener("riko:assistantMessage", () => {
      const id = state.activeConversationId;
      if (id) loadMessagesForConversation(id);
    });
  }

  window.RikoConversations = {
    init,
    getActiveConversation,
    setActiveConversation,
    createNewConversation,
    continueLastChat,
  };

  window.addEventListener("DOMContentLoaded", () => {
    try {
      init();
    } catch (e) {
      console.error("Conversations init failed", e);
    }
  });
})();

