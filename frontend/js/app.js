// 电商智能体前端：登录/注册 + SSE 流式对话（Web 原生，无框架）。
// 对话接口为 POST，故用 fetch + ReadableStream 解析 SSE，而非 EventSource（仅支持 GET）。

(function () {
  "use strict";

  // 后端 API 地址。前后端已由 FastAPI 同源托管（访问 http://127.0.0.1:8000/ 即前端），
  // 空串走相对路径即可。若前端独立部署（file:// 或独立静态服务器），改为 "http://localhost:8000"。
  const API_BASE = "";

  const state = {
    token: localStorage.getItem("token") || "",
    username: localStorage.getItem("username") || "",
    conversationId: null,
    mode: "login", // login | register
  };

  const els = {
    authPanel: document.getElementById("auth-panel"),
    chatPanel: document.getElementById("chat-panel"),
    userArea: document.getElementById("user-area"),
    usernameLabel: document.getElementById("username-label"),
    logoutBtn: document.getElementById("logout-btn"),
    tabLogin: document.getElementById("tab-login"),
    tabRegister: document.getElementById("tab-register"),
    authForm: document.getElementById("auth-form"),
    username: document.getElementById("username"),
    password: document.getElementById("password"),
    authSubmit: document.getElementById("auth-submit"),
    authError: document.getElementById("auth-error"),
    messages: document.getElementById("messages"),
    chatForm: document.getElementById("chat-form"),
    chatInput: document.getElementById("chat-input"),
  };

  function setMode(mode) {
    state.mode = mode;
    els.tabLogin.classList.toggle("active", mode === "login");
    els.tabRegister.classList.toggle("active", mode === "register");
    els.tabLogin.setAttribute("aria-selected", String(mode === "login"));
    els.tabRegister.setAttribute("aria-selected", String(mode === "register"));
    els.authSubmit.textContent = mode === "login" ? "登录" : "注册";
    els.authError.textContent = "";
  }

  function renderAuthState() {
    if (state.token) {
      els.authPanel.classList.add("hidden");
      els.chatPanel.classList.remove("hidden");
      els.userArea.classList.remove("hidden");
      els.usernameLabel.textContent = state.username;
    } else {
      els.authPanel.classList.remove("hidden");
      els.chatPanel.classList.add("hidden");
      els.userArea.classList.add("hidden");
    }
  }

  function authHeaders() {
    const headers = { "Content-Type": "application/json" };
    if (state.token) headers.Authorization = "Bearer " + state.token;
    return headers;
  }

  async function handleAuth(event) {
    event.preventDefault();
    els.authError.textContent = "";
    const username = els.username.value.trim();
    const password = els.password.value;
    const endpoint = API_BASE + (state.mode === "login" ? "/api/login" : "/api/register");
    try {
      const resp = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        els.authError.textContent = data.detail || "操作失败，请重试。";
        return;
      }
      if (state.mode === "register") {
        setMode("login");
        els.authError.textContent = "注册成功，请登录。";
        els.password.value = "";
        return;
      }
      state.token = data.access_token;
      state.username = username;
      localStorage.setItem("token", state.token);
      localStorage.setItem("username", state.username);
      state.conversationId = null;
      els.messages.innerHTML = "";
      renderAuthState();
    } catch (err) {
      els.authError.textContent = "网络错误，请稍后重试。";
    }
  }

  function logout() {
    state.token = "";
    state.username = "";
    state.conversationId = null;
    localStorage.removeItem("token");
    localStorage.removeItem("username");
    renderAuthState();
  }

  function appendMessage(role, text) {
    const div = document.createElement("div");
    div.className = "msg " + role;
    div.textContent = text;
    els.messages.appendChild(div);
    els.messages.scrollTop = els.messages.scrollHeight;
    return div;
  }

  function handleSseFrame(frame, assistantMsg) {
    let event = "message";
    let data = "";
    for (const line of frame.split("\n")) {
      if (line.startsWith("event: ")) event = line.slice(7).trim();
      else if (line.startsWith("data: ")) data += line.slice(6);
    }
    if (!data) return;
    let payload;
    try {
      payload = JSON.parse(data);
    } catch {
      return;
    }
    if (event === "token") {
      assistantMsg.textContent += payload.delta || "";
    } else if (event === "done") {
      state.conversationId = payload.conversation_id || state.conversationId;
    }
    els.messages.scrollTop = els.messages.scrollHeight;
  }

  async function handleChat(event) {
    event.preventDefault();
    const text = els.chatInput.value.trim();
    if (!text) return;
    els.chatInput.value = "";
    appendMessage("user", text);
    const assistantMsg = appendMessage("assistant", "");

    try {
      const resp = await fetch(API_BASE + "/api/chat", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({ conversation_id: state.conversationId, message: text }),
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        assistantMsg.textContent = err.detail || "请求失败，请稍后重试。";
        return;
      }
      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let idx;
        while ((idx = buffer.indexOf("\n\n")) !== -1) {
          const frame = buffer.slice(0, idx);
          buffer = buffer.slice(idx + 2);
          handleSseFrame(frame, assistantMsg);
        }
      }
    } catch (err) {
      assistantMsg.textContent = "网络错误，请稍后重试。";
    }
  }

  els.tabLogin.addEventListener("click", () => setMode("login"));
  els.tabRegister.addEventListener("click", () => setMode("register"));
  els.authForm.addEventListener("submit", handleAuth);
  els.chatForm.addEventListener("submit", handleChat);
  els.logoutBtn.addEventListener("click", logout);

  setMode("login");
  renderAuthState();
})();
