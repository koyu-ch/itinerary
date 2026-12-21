# AI 智慧旅遊行程規劃助手

使用 Groq 按照出發地、目的地、日期、人數、預算、步調與偏好安排每日行程。Python 檢查天數、活動數量和費用。使用者可修改上一版行程，或指定日期與時段以保留其餘安排。

網站使用繁體中文呈現行程、三餐與費用說明，圖片搜尋用的原文地名獨立保存。相同旅遊需求在目前工作階段會保留已生成或已修改的行程，初次生成結果另提供 24 小時的快取。指定的雪梨四天行程可從「載入 1/20 雪梨四天行程」按鈕還原，或使用網址參數 `?itinerary=sydney-2027-01-20` 開啟。原始截圖的第一天下午修改可在還原版本中重現，也可以使用 `?itinerary=sydney-2027-01-20-revised` 直接開啟修改後行程。這兩個版本的費用是還原的原始粗估值。

可輸入必訪項目、想避開的安排、餐飲需求與同行者的偏好。行程表會列出每個必訪項目的日期及時間，找不到對應活動名稱時會標示。指定時段的修改也會確認原有必訪項目是否仍在行程中。

網站的「手動編輯」可以直接新增、移除或改動活動和三餐。儲存時會檢查時間、保留已知費用，並把受影響的估價標為待確認。此操作不使用 Groq。

按下「確認行程並生成旅遊指南」即可下載手帳風 PNG。指南把天數排成橫向欄位，以箭頭串連活動，附上當地時間、三餐與費用摘要。常見地標會使用相符的手繪插畫。其他景點會用活動名稱比對維基百科的地理條目，再查找維基共享資源上有公開授權的照片，附上作者與來源。匯出使用 Pillow，Linux 部署透過 `packages.txt` 安裝 Noto Sans CJK 字型。

下午活動若預計在 17:00 結束，仍列為下午。離開時間超過 17:00 的下午活動會列到晚上，並保留原本的起訖時間。

全程自由時間上限：1 至 3 天最多 1 個，4 天以上最多 2 個。未安排活動的空白時段及以自由時間為名的活動均計入上限；確實被跨時段活動涵蓋的時段會標示活動延續。AI 初稿不符合限制時，系統先要求模型修正，若仍超過限制就依當天區域及可用時間補排低強度的具體活動建議，受影響的費用標為待確認。手動修改與指定範圍修改時仍會檢查上限。悠閒步調以低強度活動、較長停留和較短移動距離為主，每天最多三筆活動。

旅行指南會使用活動的景點正式名稱（image_title）、每天的英文城市名稱（image_city）、活動名稱與必要的地點說明查找圖片。系統先找維基百科條目上的授權圖片，再使用景點與城市名稱搜尋 Wikimedia Commons 的圖片與景點分類。缺少相符的景點圖片時，改用有明確「活動示意圖」標籤的類型插畫；若一整天都缺少特定景點圖，可再加入有標示的地區參考照。

手帳版插畫 `assets/landmark-stickers.png`、`assets/travel-stickers.png`、`assets/seoul-stickers.png`、`assets/sydney-stickers.png` 與 `assets/activity-stickers.png` 使用內建 ImageGen 生成。生成提示詞如下。

> Generate a transparent PNG sticker atlas for a world travel-journal app, exactly eight equally spaced standalone small editorial illustrations, 4 columns × 2 rows, landscape 3:2, each sticker centered with large transparent padding of at least 12% on every side. Each is a generic activity category and must not depict any identifiable real landmark. In reading order: row 1: an anonymous museum with simple stone columns and a framed painting; green park/nature with trees, path, hills and flowers; a generic sandy beach and blue ocean with a small seashell; a cheerful market scene with striped awning and two shopping bags. Row 2: a café table with pastry, coffee and plate of food; a generic railway train/bus transport scene with no text; relaxed free time with an open book, tea and bench; city sightseeing with folded map, camera, small compass and unobtrusive stylized generic rooftops. Cute hand-drawn travel diary style, colored pencil with warm paper highlights and sepia brown outlines, soft watercolor, terracotta, muted sage, gentle sky blue, similar aesthetic to travel journal stickers. All eight artwork groups separate, no text, letters, logos, labels, backgrounds, grid lines, or overlap; transparent area between all stickers.

> Use case: illustration-story. Create a reusable transparent atlas of exactly six separate Sydney Australia travel-journal landmark stickers with a consistent cute colored-pencil storybook travel diary style, warm sepia outlines, muted terracotta, cream, eucalyptus greens, sky blue, airy realistic geography. Landscape 3:2, precisely 3 equal columns by 2 equal rows, each artwork complete and centered with generous clear transparent margins; no overlap, no grid lines or full backgrounds. Reading order: top left Sydney Opera House with white sail shells on the Sydney Harbour waterfront; top center the Blue Mountains Three Sisters sandstone rock formations at Echo Point, blue-hazed eucalyptus canyon; top right The Rocks historic Sydney stone terrace houses and cobbled laneway; bottom left Sydney Tower Eye, distinctive golden circular observation pod on tall slim shaft with Sydney city skyscrapers; bottom center Bondi Beach's famous crescent golden sand, ocean waves and iconic white Bondi Pavilion, no unrelated landmarks; bottom right a small sightseeing ferry cruising Sydney Harbour with the recognizable steel arch Sydney Harbour Bridge. Each place identifiable, sized for small guide stickers. No text, words, numbers, logos, watermarks or decorative objects outside cells. Genuine transparent background.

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
