# 旅程簿 GitHub Pages 版

GitHub Pages 的發佈來源為 `tripfolio-pages` 分支的 `/docs`。臺北範例、範例行程修訂與範例餐宿建議在瀏覽器執行。

即時規劃使用獨立的 Worker。以 `node pages-backend/build.mjs` 產出 `dist/server/index.js`，部署後將 Worker 的 HTTPS 網址填入 `docs/assets/config.js` 的 `apiOrigin`。跨來源規則允許 `https://koyu-ch.github.io`。

即時規劃使用訪客在介面輸入的 Groq 金鑰，SerpApi 與 Brave Search 金鑰為選填。後端不使用共用金鑰，前端不持久儲存金鑰。
