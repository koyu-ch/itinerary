# AI 智慧旅遊行程規劃助手

使用 Groq 按照出發地、目的地、日期、人數、預算、步調與偏好安排每日行程。Python 檢查天數、活動數量和費用。使用者可修改上一版行程，或指定日期與時段以保留其餘安排。

可輸入必訪項目、想避開的安排、餐飲需求與同行者的偏好。行程表會列出每個必訪項目的日期及時間，找不到對應活動名稱時會標示。指定時段的修改也會確認原有必訪項目是否仍在行程中。

網站的「手動編輯」可以直接新增、移除或改動活動和三餐。儲存時會檢查時間、保留已知費用，並把受影響的估價標為待確認。此操作不使用 Groq。

按下「確認行程並生成旅遊指南」即可下載手帳風 PNG。指南把天數排成橫向欄位，以箭頭串連活動，附上當地時間、三餐與費用摘要。常見地標會使用相符的手繪插畫。其他景點會用活動名稱比對維基百科的地理條目，再查找維基共享資源上有公開授權的照片，附上作者與來源。匯出使用 Pillow，Linux 部署透過 `packages.txt` 安裝 Noto Sans CJK 字型。

下午活動若預計在 17:00 結束，仍列為下午。離開時間超過 17:00 的下午活動會列到晚上，並保留原本的起訖時間。

手帳版插畫 `assets/landmark-stickers.png`、`assets/travel-stickers.png` 與 `assets/seoul-stickers.png` 使用內建 ImageGen 生成。生成提示詞如下。

> Use case: illustration-story. Generate a reusable transparent atlas of six separate Seoul travel-journal landmark stickers matching the art style of the attached existing icon atlas only. Landscape 3:2 with 3 equal columns by 2 equal rows and generous clear margins per cell, no backgrounds, no overlaps, no text or labels. In reading order: upper left Gyeongbokgung in Seoul, a traditional Korean palace hall with sweeping gray tiled roof, red pillars, green dancheong and courtyard flagstones; upper middle Bukchon Hanok Village, a sloped alley between Korean gray-tile hanok houses; upper right N Seoul Tower on the wooded Namsan hill, slim white shaft and characteristic circular observation deck with antenna; lower left Myeongdong, lively shopping street with warm storefronts and compact street food stalls, signs without readable lettering; lower center Dongdaemun Design Plaza, recognizable futuristic rounded silvery building and its flowing panels; lower right Cheonggyecheon Stream in central Seoul, stone-lined pedestrian stream and small crossing beneath city buildings. Cute editorial hand-drawn pencil travel diary style, sepia outlines, warm cream highlights, terracotta red, sage green, sky blue, airy depth. Each location clearly identifiable. Exactly six illustrations, one per cell. No characters outside the scenes, no numbers, no watermarks, no lettered signage.

> Use case: illustration-story. Create a reusable transparent atlas of six separate travel-journal landmark stickers, based on the attached image solely as the style reference. Landscape 3:2, precise 3-column by 2-row uniform grid. Every artwork is fully contained and centered in its equal rectangular cell with generous blank transparent margins; no cell boundaries or backgrounds. In reading order: top left Tokyo Tower, recognizable orange-and-white tapered lattice beside a few buildings; top center Senso-ji Kaminarimon, the wide vermilion temple gate with a big red paper lantern; top right Tokyo Skytree, the distinctive tall light-blue broadcasting spire; bottom left Shibuya scramble crossing, with broad zebra stripes and Hachiko dog statue; bottom center Kyoto Kiyomizu-dera, its wooden hillside terrace with reddish roof and green foliage; bottom right Osaka Castle, its distinctive white walls and tiered green copper roofs. Cute hand-drawn storybook travel diary style, subtle colored pencil texture, earthy brown outlines, cream highlights, terracotta, soft green and sky blue. Shapes legible as small stickers. Leave at least 12 percent transparent padding around the artwork within each cell. Exactly six stickers, one per cell. No text, letters, numbers, labels, arrows, logos or watermarks.

> Use case: illustration-story. Match the supplied travel-journal illustration reference. Landscape 3:2 transparent sticker atlas, exact evenly spaced 3 columns by 2 rows. No cell backgrounds; six separate artworks centered in their own equal cell with generous 12% transparent margin on every side. In reading order: upper left a small commercial airplane with portholes flying above two cream clouds, a generic travel transport pictogram; upper center the recognizable Seiko House Ginza historic stone corner facade with its square clock tower, street-level perspective; upper right Nakamise-dori in Asakusa, a compact traditional shopping arcade with red little awnings and quiet morning light; lower left the Sumida River promenade in Tokyo, calm blue river, simple iron bridge and cherry trees along the embankment, without adding unrelated landmarks; lower center Shiba Park, grassy park paths with green trees and the orange Tokyo Tower visible behind the trees; lower right an ochre travel suitcase with a small sky-blue camera and a pale pink five-petal blossom, a decorative guide header vignette. Use the same cute colored-pencil and storybook journal finish, soft tactile grain, sepia outlines, terracotta and pastel colors. No written text, numbers, captions, arrows, logos or watermarks, and no objects crossing between cells.

示範景點有三張已核對的 CC0 1.0 照片，可用於離線匯出。 [東京鐵塔（Harry Wang）](https://commons.wikimedia.org/wiki/File:Tokyo_Tower_at_nighttime.jpg) · [清水寺（Bernard Spragg. NZ）](https://commons.wikimedia.org/wiki/File:Kiyomizu-dera_Temple.Kyoto._Japan_%2850361443956%29.jpg) · [大阪城（くるくるすうがく）](https://commons.wikimedia.org/wiki/File:%E6%97%A5%E6%9C%AC%E5%BA%AD%E5%9C%92%E3%81%8B%E3%82%89%E6%9C%9B%E3%82%80%E5%A4%A7%E9%98%AA%E5%9F%8E.jpg)

網站以 `curl` 查詢 Wikimedia API。公開部署時可在環境變數 `WIKIMEDIA_CONTACT` 填專案網址或維護者的公開聯絡方式。 [Wikimedia User-Agent 規範](https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy/en)

## Colab

在 Google Colab 上傳 `AI_Travel_Planner.ipynb`。在左側「密鑰」新增 `GROQ_API_KEY`，允許筆記本存取，再由上往下執行。筆記本已包含與網站相同的規劃程式。

## 網站

啟動後可用京都範例試看行程、修改和費用計算。若要請 AI 生成自己的行程，請先設定環境變數 `GROQ_API_KEY`，或在本機的 `.streamlit/secrets.toml` 新增同名密鑰。

```shell
pip install -r requirements.txt
streamlit run app.py
```

部署時，將專案放在 GitHub，於 Streamlit Community Cloud 選擇該儲存庫，入口設為 `app.py`。在網站進階設定的 Secrets 欄位設定 `GROQ_API_KEY`。正式網址應允許老師直接開啟；用未登入的瀏覽器測試生成行程、查閱費用、指定時段修改及預算更新。

## 費用怎麼算

使用同一幣別的全團全程金額。機票或跨城交通、住宿、當地交通、餐飲、門票及其他適用費用各自列項。已知金額優先，粗估以區間顯示；待確認費用不納入合計，預算狀態反映資料是否完整。費用、營業時間及交通安排請在出發前向業者或景點確認。

### Agoda 住宿查價

在伺服器環境變數或 Streamlit Secrets 設定 `AGODA_LITE_URL`、`AGODA_SITE_ID`、`AGODA_API_KEY`。端點使用 Agoda 合作夥伴提供的 HTTPS 位址。憑證僅供伺服器使用。

按「生成行程」時會一起查價，先以行程首日為入住、末日為退房，旅遊人數視為成人。當日往返行程略過住宿查價。內建常見城市的 Agoda 代碼，也可設定 `AGODA_CITY_IDS`，例如 `'{"首爾": 14690}'`。代碼可查閱 Agoda Partner Center 提供的飯店資料。

API 查價成功時顯示每晚參考價與 Agoda 連結。未設定憑證、城市無對應代碼或 API 無法取價時，仍提供 Agoda 網站連結。確認稅費、房間數和全程總額後，再把金額填到「已知費用」的住宿欄。[Agoda Affiliate Lite 查價文件](https://partners.agoda.com/Content/Documents/AffiliateLiteApi/Affiliate_Lite_API_V2.0.pdf)
