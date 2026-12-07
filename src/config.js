// 图片后端（见 server/ 与 docs/picsrc-api.md）的地址。
// 默认空字符串 = 与页面同源（由 server/app.py 同时托管页面和接口）。
// 前后端分开部署时，在页面里先定义 window.KIKEN_API_BASE = "https://api.example.com"。
const API_BASE = window.KIKEN_API_BASE || "";

// 管理密钥不写在代码里：首次上传/删除时询问，只保存在当前标签页的 sessionStorage 中。
function getUploadToken() {
    let token = sessionStorage.getItem("uploadToken");
    if (!token) {
        token = prompt("请输入管理密钥（ADMIN_TOKEN）") || "";
        sessionStorage.setItem("uploadToken", token);
    }
    return token;
}

// 密钥错误时清掉缓存，下次重新询问
function forgetUploadToken() {
    sessionStorage.removeItem("uploadToken");
}

// 兼容两种返回格式：新后端返回 "/Files/x.jpg"；旧 Picsrc 返回不带协议的 "host:port/Files/x.jpg"
function imageSrc(url) {
    if (/^(https?:)?\/\//.test(url)) return url;
    if (url.startsWith("/")) return API_BASE + url;
    return "http://" + url;
}
