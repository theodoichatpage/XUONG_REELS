---
name: chu-bynex-video
description: Dựng chữ Bynex cho video pixel trong Xưởng Reels, giữ cỡ chữ nguồn, ghép dấu khi thiếu và soát màu vàng, độ dày viền, vùng hình được bảo vệ.
---

# Chữ Bynex trên video pixel

- Với video con dế, mẫu phông là XFVN-Bynex-Regular.ttf và XFVN-Bynex-Bold.ttf do người dùng cung cấp. Nạp phông từ vị trí cấu hình. Bản VI dùng XFVN Bynex Regular cho mọi chữ được dựng lại. Giữ điểm nhấn bằng màu, cỡ và viền của nguồn. Không tự đổi phông cho video có mẫu chữ khác.
- Kiểm tra glyph thật trước khi dựng. Hai tệp XFVN có dấu tiếng Việt của mẫu này. Dùng glyph nguyên bản; ghép dấu theo pixel chỉ với glyph thiếu. Ký hiệu ≈ của bộ tệp này cần ghép ở bước dựng.
- Dùng duy nhất vàng **#FDD140** (RGB 253, 209, 64) cho các điểm nhấn vốn màu vàng. Đây là màu chốt từ trung vị vùng mực gốc ở 2,00 / 15,00 / 23,00 giây (RGB lần lượt 252/209/64, 254/210/62, 253/209/64). Chữ thường giữ trắng kem. Số nhiệt độ ở cảnh lạnh giữ xanh theo nguồn; kết quả quy đổi nhỏ giữ trắng kem như nguồn.
- Viền tối **#120B14** (RGB 18, 11, 20), dày **4 px ở chiều rộng 720 px** cho dòng chính, dòng phụ cần đọc và nhiệt độ nổi bật. Độ dày này là trung vị các đoạn tối đo vuông góc với mép mực ở ba khung gốc. Quy đổi theo chiều rộng đầu ra, khoảng **6 px ở 1080 px**. Nhãn nhỏ trên vật thể giữ viền mảnh hoặc không viền theo nguồn. So riêng viền với độ đậm phần ruột, tránh viền tràn lấp lòng chữ.
- Lấy chiều cao mực, vị trí và khoảng cách dòng từ đúng khung gốc. Giữ tỷ lệ nét. Chừa khoảng cho dấu tiếng Việt và vùng hiển thị bộ đếm. Không dùng độ rộng hộp làm lý do kéo bẹt chữ.
- Đối chiếu khung gốc và bản xuất tại 2,00, 15,00, 23,00 giây. Giữ phép cộng **30 tiếng gáy + 40 = 70 °F ≈ 21 °C**. Chặn vùng xóa chữ khỏi mặt trăng, râu dế và nhiệt kế.
- Tính khoảng hở giữa các dòng sau khi đã vẽ dấu và viền. Ở phần mở đầu con dế, đặt đáy hộp chữ đã viền lần lượt gần y=212, 279, 320 tại 720 × 1280 để cách dấu trên và chừa bộ đếm bên dưới. Mốc vị trí này dành riêng cho mẫu con dế.

## Xóa chữ sát chi tiết động

- Tạo hai mặt nạ riêng trên mỗi khung: vùng mực và viền của chữ cũ, và vùng cần bảo vệ của hình. Mặt nạ xóa = mặt nạ chữ trừ vùng bảo vệ đã nới nhẹ. Không vá toàn bộ hình chữ nhật. Lấy pixel bảo vệ từ chính khung đang dựng để giữ đúng pha chuyển động và màu.
- Với chữ CHIRPS trên mẫu con dế, lấy hình mực trắng từ khung tham chiếu 60, ngưỡng màu trắng trung tính và kiểm chữ còn hiện trên khung hiện tại trước khi xóa. Chỉ nới mặt nạ 4 px để gỡ viền. Loại trừ các nét xanh/lục của vòng sóng và râu dế trong vùng vá. Đặt nhãn VI dưới vòng đếm để dấu tiếng Việt không đè lên chấm.
- Mẫu 720 × 1280 có 14 ô của vòng đếm tại các góc trái (356,316), (326,322), (386,322), (302,342), (410,342), (290,368), (422,368), (290,400), (422,400), (302,426), (410,426), (326,446), (386,446), (356,452). Đây là tọa độ riêng của mẫu. So từng khung 3–422. Với bố cục khác, theo dõi vật thể từ ảnh gốc và đo vị trí lại.
- Kiểm hồi quy bằng khung 203 (đếm 15) và 215 (đếm 16). So gốc, bản cũ và bản sửa. Kiểm bốn ô gần chữ nhất qua toàn bộ 420 khung, cả vị trí, độ sáng và thời điểm bật/tắt. So pixel ngoài vùng chữ sau khi mã hóa để tách sai khác nén khỏi lỗi mất chi tiết.

## Thay tên kênh viết dọc trên vật thể

- Tách ba việc: nhận dạng nội dung tên nguồn, tìm đúng vùng tên xuất hiện trên hình, rồi xóa và kiểm tên mới. Chỉ nhận ra nội dung tên chưa đủ để thay đúng vị trí.
- Lấy tên hiển thị, @handle và tên logo từ thông tin video nếu có. Dùng chúng làm từ khóa gợi ý, vì kênh đăng lại có thể khác chữ ký trong hình. Soát khung đầu/giữa/cuối và trước/sau chuyển cảnh. Ưu tiên watermark lặp lại ở mép khung, chữ nhỏ, ký tên trong hình và chữ bám vào đạo cụ.
- OCR vùng nghi có tên ở nguyên hướng, xoay 90° hai chiều cho dòng chữ xoay nguyên khối, và tách glyph rồi ghép từ trên xuống cho chữ xếp dọc. Tăng kích thước vùng cắt và đối chiếu tối thiểu hai khung rõ khi có thể. Ghi nhận chính văn bản cũ, hướng đọc, hộp chữ và những đoạn có mặt. Giữ nhãn, đơn vị và phần hình bên cạnh.
- Trên từng khung, theo dõi nét chữ hoặc điểm mốc của vật thể rồi kiểm lại vị trí bằng mẫu chữ nguồn. Khi mất dấu vì cắt cảnh, kéo khung, che khuất hoặc đổi tỷ lệ, tìm lại trên khung hiện tại. Khi chưa đủ tín hiệu, giữ nguyên khung và tiếp tục tìm; không đặt tên mới ở tọa độ cuối cùng. Với chữ xếp dọc dùng mặt nạ từng glyph; mở viền đủ xóa nét cũ, không phủ cả một cột gỗ.
- Trước khi xác nhận đoạn đã thay, đối chiếu một ảnh gốc và một ảnh xuất cùng khung. Kiểm chữ nguồn không còn song song, tên mới đúng chữ, cùng hướng và vừa cỡ; kiểm các bóng đổ, màu nền, vật thể di chuyển và lần hiện lại sau khi ra khung. Nếu không có ứng viên khớp tên thì báo không thấy tên trong hình, không tự đổi chữ mô tả.
- Với mẫu con dế, cột gốc đọc là **SCIENCE IN 8BIT**. Dùng 7 ký tự đầu **SCIENCE** làm mẫu đối chiếu hình dạng ở nhiều cỡ. Dò cục bộ qua khung liền kề, rồi dò lại vùng rộng khi camera dịch chuyển, đổi tỷ lệ hoặc chuyển cảnh. Bám mặt nhiệt kế để thu hẹp tìm kiếm, không lấy một độ lệch cố định từ thân nhiệt kế làm tọa độ cột chữ.
- Dùng mặt nạ nét cột gốc đã căn theo khung, chỉ nới vài pixel quanh mực thật để xóa viền, giữ gỗ và vạch nhiệt kế. Dựng tên **SCIENCE OF PIVOLTO** tại đúng cột vừa xóa. Nếu mẫu rời khung hoặc không đủ tín hiệu thì không vẽ tên mới ở vị trí cũ.
- Kiểm cạnh nhau các khung 0, 125, 260, 417, 435, 450, 514, 610, 690 và 895. Bản trước lệch tới 16 px ở khung 514. Đánh trượt khi còn hai cột tên, khi tên vẽ lên nền ngoài vật thể, hoặc khi đã xóa phải vạch và chi tiết gỗ.

## Nút Theo dõi pixel khi được yêu cầu

- Dùng Bynex, nền tối cạnh gãy pixel, viền theo màu nhấn của kênh. Giữ một dòng chữ. Con trỏ pixel bấm rồi nút đổi từ «+ THEO DÕI» sang «ĐÃ THEO DÕI». Căn sao cho không che mặt nhân vật, bộ đếm hoặc cột tên kênh.
- Với yêu cầu chừa đúng 10 khung cuối, đếm theo khung đã xuất. Từ 1.1.2 mọi bản xuất 24 fps CFR: bản con dế có **717 khung** (29,875 s, khung ra k lấy khung nguồn min(895, round(k×30/24))). CTA vẽ ở khung ra **654–706**, con trỏ bấm và tiếng ting ở **khung 684 (28,5 s)**, khung **707–716 sạch** CTA, chữ, lời và ting. Kiểm khung 706 và từng khung trong đoạn sạch.

- Nút Xuất lấy tên từ ô Tên kênh của công việc. Hiện tên dưới nhãn đã dịch trong cùng thẻ, mỗi dòng có vùng riêng. Dùng Bynex khi bộ ký tự hỗ trợ, giữ chữ địa phương rõ nét trên lưới pixel ở các bản còn lại. Mặc định bật cho cấu hình mới. Tôn trọng tùy chọn Theo dõi pixel đã lưu.
- Luồng dựng chung xác định tổng số khung trước khi dựng thẻ, tính theo tốc độ và giới hạn xuất. Khung cuối còn nút có chỉ số tổng số khung trừ 11. Đoạn ngắn từ 10 khung trở xuống để trống nút.
- Ghép một tiếng ting ngắn tại đúng chỉ số khung con trỏ đổi trạng thái. Dừng hiệu ứng trước đoạn 10 khung sạch. Nếu tắt tùy chọn Theo dõi thì không thêm tiếng ting.

## Độ đậm và cỡ chữ cho bản TH, KO, JA

- Đối chiếu từng dòng với video gốc tại cùng khung. Đo chiều cao nét thân chữ, chiều rộng vùng chữ, khoảng cách dòng và độ dày viền. Dùng các số đo theo độ phân giải nguồn. Với tiếng Thái, đo riêng phần dấu trên và dưới để chừa đủ chỗ.
- Ưu tiên Regular cho dòng có nét thường và Bold cho điểm nhấn khi video gốc dùng nét đậm hoặc khi bản Regular nhìn mỏng hơn nét nguồn. Chọn theo từng dòng. Giữ màu nhấn, trật tự các dòng và cỡ chữ theo nguồn. Chọn đúng biến thể độ đậm của phông hỗ trợ ngôn ngữ và tránh kéo giãn chữ hoặc làm đậm bằng cách tăng cỡ, tăng viền.
- Khi triển khai bản TH, dựng chữ với trình định hình hỗ trợ chữ Thái để ghép nguyên âm và dấu thanh đúng vị trí. Đối chiếu khung xuất ở kích thước phát thực tế. Kiểm các dấu không dính nhau, không bị cắt và các dòng giữ khoảng cách như mẫu. Thử cả Regular và Bold ở cùng chiều cao thân chữ khi khó chọn.

### Bộ XFVN Bynex người dùng cung cấp

- Thư mục phông: C:\Users\PC\Documents\Codex\2026-12-16\i\outputs. Lấy hai tệp XFVN-Bynex-Regular.ttf và XFVN-Bynex-Bold.ttf từ thư mục này làm nguồn cho video có phong cách Bynex.
- Đã kiểm tra cả hai bảng ánh xạ glyph. Mỗi tệp có 87 mã chữ Thái, 192 mã kana, 20.992 mã CJK và 11.172 âm tiết Hangul. Các câu mẫu VI, TH, KO, JA đều có glyph. Kiểm lại toàn bộ chuỗi nội dung cụ thể trước khi dựng, đặc biệt với ký hiệu toán, ký tự hiếm và ký tự tên kênh. Cả hai tệp thiếu ký hiệu ≈.
- Bản TH dùng glyph Thai có sẵn và trình định hình chữ để giữ dấu đúng vị trí. Dùng Regular hoặc Bold theo độ dày nét của từng dòng trên video nguồn, sau khi đã cân cùng chiều cao thân chữ. Áp dụng cùng cách chọn độ đậm cho KO và JA.

- Quy tắc chốt cho VI là chỉ dùng XFVN Bynex Regular, mỗi dòng nội dung chỉ vẽ một lần. Với EN, TH, KO và JA chọn Regular hoặc Bold theo độ đậm trong khung nguồn.

## Số đo đã chốt cho mẫu con dế (Xưởng 1.1.2, đo trên video nguồn 720 × 1280)

- **Thân chữ = chiều cao chữ H** (không tính dấu). Không cân theo hộp mực có dấu: cách cũ làm chữ VI chỉ cao ~26 px so với 42 px của gốc.
  - Dòng chính 42 px (đỉnh thân y 180 / 232); cảnh 605–661 và 717–815 dùng hai dòng 28 px (y 180 / 218); "COUNT 14 SECONDS" 28 px tại y 284 (khung nguồn 44–115); "STOP!" 44 px tại y 176.
  - Chữ phụ: CHIRPS 28 px (x 360, y 470); TEETH 28 px (y 868); "= 70 °F" 84 px; "≈ 21 °C" 28 px (từ khung 465); 55 °F 79 px (577–661); 70 °F ấm 79 px (689–717).
- Bynex là phông vector: Regular cỡ 59 cho thân 42, cỡ 40 cho thân 28. Ký tự chuẩn đo thân theo thứ tiếng: H (VI/EN), ก (TH, nhân 0,82 để cân độ nặng với Latin), 가 (KO), 日 (JA).
- Chọn kiểu: VI chỉ Regular; TH/KO/JA Bold (nét nguồn đậm). Viền tối nới 5×5 + bóng đổ lệch (+2, +2).
- Dòng quá rộng 652 px: **ngắt dòng ở khoảng trắng / dấu câu gần giữa trước**, chỉ giảm cỡ khi vẫn không vừa (ghi vào báo cáo "giam_co"). Không bóp ngang.
- Xóa chữ nguồn bằng trung vị từng hàng trời của **chính khung đó** (không dán khung 0 – từng để lại bóng nhiệt kế). Mặt nạ: nét sáng hơn mức trời + viền tối + điểm mép lệch màu trời > 22 quanh nét, nới 7 × 7, trừ vùng nhiệt kế/cột (x_cat, y_cat).
- EN giữ nguyên chữ gốc (chỉ thay tên kênh trên cột). TH/KO/JA giữ số °F của nguồn; VI đổi nhãn nhiệt kế °C và các số lớn (12,8 °C, 21,1 °C).
- Kiểm hồi quy: `tu_kiem.k_mau_de_vi` (68 dòng 4 thứ tiếng lệch ≤ 1,5 px, không dòng nào phải giảm cỡ) + ảnh A/B `outputs/Nghiem_thu_1.1.2/ab_chu_goc_vs_ban_dich.jpg`.
- Dấu "+" (1.1.3): XFVN Bynex có dấu "+" nhỏ và cao hơn nguồn. Vẽ bằng ô pixel: rộng 32/42, cao 30/42, nét dọc 8/42, nét ngang 6/42 theo thân chữ, tâm ở giữa thân (`mau_de._cong`).

## Luồng chung (mọi video, Xưởng 1.2.0 — `chu_bynex.py`, `dung.dung`)

- Không phụ thuộc mẫu con dế. Mỗi dòng OCR được đo **một lần trên khung nguồn đầu tiên thấy dòng đó** (`chu_bynex.do_dong`): mặt nạ màu chữ trong hộp → thân chữ = dải hàng dày đặc dài nhất (hàng có ≥ 35 % số điểm của hàng đậm nhất), nên dấu, phần nhô không làm sai số đo; nguồn chữ thường thì dải đó là chiều cao chữ x. Đo thêm tỉ lệ nét/thân (biến đổi khoảng cách) và viền (màu vòng sát nét, dày tới khi vòng ngoài hết màu viền).
- Cỡ font: thân chữ vẽ ra = thân đo (ký tự chuẩn H/ก×0,82/가/日; chữ thường EN/VI đo theo x). Chữ có dấu không bị thu vì cỡ không tính dấu.
- Kiểu: VI luôn Regular; EN/TH/KO/JA chọn Regular hoặc Bold theo tỉ lệ nét/thân nguồn gần với Bynex nào hơn.
- **EN giữ nguyên điểm ảnh gốc** khi chữ Codex sửa vẫn giống chữ đang có (≥ 80 %); chỉ xóa và vẽ lại dòng tên kênh hoặc dòng sai khác.
- Bố cục: tâm khối thân chữ đặt đúng tâm dải thân nguồn, ngang giữa hộp. Rộng tối đa = max(1,25 × hộp, hộp + 16 % khung), không vượt mép. Quá rộng thì ngắt 2 dòng **chỉ khi bên dưới không có dòng khác đang hiện**, ngắt cân hai nửa, không tách cụm số + đơn vị (`CUM_SO`: "70 °F", "+1", "500 ml"); JA ngắt sau dấu câu, KO giữa ký tự, TH chỉ ở khoảng trắng. Vẫn không vừa mới giảm cỡ (bước 4 %, ghi `giam_co`).
- Nhật ký xuất ghi từng dòng: thân nguồn, chữ hoa/thường, nét/thân → mỗi bản: font, cỡ, thân vẽ, số dòng, giảm cỡ.
- 24 fps CFR cho mọi nguồn: khung ra j lấy khung nguồn round(j·tốc·fps_nguồn/24); nguồn 20 fps lặp khung (12 s → 288 khung), nguồn hết khung sớm thì lặp khung cuối. Ở 1× thời lượng giữ nguyên.

- Luồng chung đo thêm chiều cao nét liền của các chữ hoa để hàng ngang thưa trong chữ pixel không làm cỡ bị đo thành vài pixel. Giữ thông số chữ nguồn riêng với kết quả xuất EN. Căn chỗ trống theo các vùng chữ cùng hiện tại từng khung. Chỉ cho xuống dòng nếu bên trên và bên dưới còn chỗ, và chừa khoảng ngang giữa các cụm cùng hàng.

- Với tên kênh và chữ di động, lấy mẫu nét từ khung OCR và xác minh lại vị trí trên chính khung đang dựng. Căn chữ mới theo hộp tại thời điểm đó và theo mốc của hộp đã dùng khi đo cỡ. Khi mẫu tên không khớp đủ rõ thì dừng vẽ tên mới. Kiểm vùng đã xóa và tên mới cùng khung, nhất là lúc vật thể bắt đầu dịch chuyển hoặc rời hình.

- Mỗi bản dịch phải qua hai phép kiểm riêng. Kiểm văn bản theo mã dòng để phát hiện bản dịch thiếu hoặc trả nguyên tiếng Anh cho KO, JA, TH; báo đúng dòng để Codex bổ sung, không tự chép tiếng Anh sang bản đích. Số và ký hiệu dùng chung được giữ theo nguồn.
- Kiểm trên cả điểm vào/ra, chuyển cảnh và lúc OCR chỉ nhận một phần của dòng. Tách hộp bố trí chữ mới khỏi vùng xóa mực. Khi vết OCR của cùng dòng có cùng lề và cùng cao độ nhưng khác chiều rộng, phủ đủ mực nguồn trong giới hạn vết đã quan sát. Ví dụ đối chiếu NONE., 1 MUSCLE và MIDDLE... ở giây 24–32 của video ngón áp út. So từng ngôn ngữ, không lấy preview VI hoặc EN làm căn cứ duyệt KO/JA/TH.

## Đọc chữ trước khi dựng (1.2.4 — `doc_chu.gop_cung_hang`, `gop_trung`, `dung.do_truoc`)
- Máy đọc chữ cùng một câu lúc ra cả câu, lúc tách mảnh ("SEND" | "THIS TO SOMEONE", "RING" | "STUCK"). Trong MỖI khung, gộp mảnh cùng hàng (chồng dọc ≥ 60 %, cao ≥ 70 % nhau, cách ≤ 1 chiều cao chữ) trước khi nối các khung thành dòng. Thiếu bước này: Codex nhận câu cụt → bản dịch sai/lặp (lỗi 1.2.3 ở 31 s, 34 s).
- Dòng chỉ đọc được một lần (cảnh lia) vẫn giữ nếu điểm ≥ 0,78 ("MIDDLE DOWN" ở 28 s bị mất ở 1.2.3); dòng rác Codex bỏ qua "bo".
- Một dòng bị nối thành hai (chữ phóng to khi hiện) → gộp thành một dòng di chuyển. Hộp chồng nhau theo chiều ngang không tính là "hàng xóm hai bên" (trước đó ép bề ngang còn 58 px → thu cỡ 0,54).
- Đo thân chữ ở 25/50/75 % thời gian hiện, lấy gần trung vị — KHÔNG đo ở khung đầu (chữ đang nảy/cảnh đang lia: "WHO SAYS THEY CAN" đo 38 thay 28 px, "RING STUCK" 32 thay 42 px).
- Câu xuống 2 dòng: dòng đầu đứng đúng chỗ chữ gốc, nở xuống; chỉ xuống dòng khi trên/dưới 1,8 chiều cao không có dòng khác.
- Ảnh cắt gửi Codex: giữ ảnh tốt nhất CHO TỪNG cách đọc, gửi ảnh của đúng chữ được chọn (1.2.5). Lấy ảnh điểm cao nhất bất kể chữ → mảnh "1" thành ảnh của dòng "OF YOUR 5", Codex dịch cả dòng thành "1" và chữ biến mất ở 2 s.
- Chốt chữ của dòng (1.2.6): lấy cách đọc ĐẦY ĐỦ NHẤT trong các cách đọc có trọng số ≥ 25 % (không phải cách đọc nhiều nhất); không cách nào đủ ("1 OF YOUR" | "OF YOUR 5") thì ghép phần thừa đầu/cuối khi hộp của nó cũng nhô ra phía đó; lần đọc thiếu nằm gọn trong hộp câu đầy đủ dùng hộp câu đầy đủ (xóa hết chữ cũ, tránh "5" thừa).

## Hồi quy chữ nhiều dòng trên nền di chuyển

- Đọc cả cụm theo bố cục và theo từng khung hình. OCR có thể chép sai, bỏ nguyên dòng hoặc rút ngắn thời gian của một dòng. Khi xuất, đối chiếu vết nét và hình gốc ở hai mép thời gian trước khi khẳng định dòng đã tắt.
- Cảnh kiểm thử là “MIDDLE DOWN / = RING STUCK” từ 28,000 s đến trước 29,000 s của video minh họa ngón tay. Ở 24 fps, đó là khung 672 đến 695, đánh số từ 0. OCR cũ chép nhầm “MIODLEDOWN” và “RIHG STUCK”, đồng thời ngắt dòng trên ở 28,17 s. Dùng dữ kiện này làm fixture, không đưa tọa độ hoặc thời gian riêng của clip vào luồng chung.
- Tách vùng xóa ra khỏi hộp dàn chữ, giữ dấu bằng ở dòng dưới, xóa phần mực và viền của cả hai dòng. Khi rèm hoặc vật thể quét qua, căn nền sạch theo chuyển động và kiểm nếp rèm, mép vàng và dây. Màu nền thay đổi không phải bằng chứng chữ đã biến mất.
- Đo chiều cao thân riêng từng dòng. Cảnh mẫu khoảng 42 px ở 720 × 1280. Giữ hai hàng như nguồn và dùng XFVN Bynex Regular cho VI. Kiểm glyph, dấu và chiều cao thân thực vẽ cho KO, TH và JA.
- Đối chiếu đủ 24 khung của cụm và hai khung sát biên ở cả VI, KO, TH, JA. Soát chữ nguồn còn sót, dòng dịch bị thiếu, chữ nhảy sang cảnh liền kề và vùng nền bị lẹm trước khi báo đạt.


## Viết lại toàn bộ nội dung chữ và ký hiệu đi kèm

- Kiểm kê tất cả nội dung đọc được trên hình gốc theo từng cảnh: chữ, chữ số, dấu câu, dấu tiếng Việt, ký hiệu toán, đơn vị, nhãn, tên kênh và biểu tượng dùng để biểu đạt cùng nội dung như X đỏ, dấu ✓ hay mũi tên. OCR là bước gợi ý. Đối chiếu từng khung vì ký hiệu đứng rời, chữ nhiều màu và dấu nhỏ có thể không xuất hiện trong kết quả OCR.
- Dựng lại toàn bộ cụm ở ngôn ngữ đích. Ký hiệu và con số dùng chung vẫn giữ nguyên nghĩa nhưng được dựng lại nguyên vẹn. Ghi riêng hộp, màu, viền, kích thước và thời điểm hiện/tắt của ký hiệu đứng rời. Bám bố cục và chuyển động nguồn theo từng khung.
- Mặt nạ xóa bao trọn mực, viền và các nét rời của từng thành phần trong cụm, kể cả khác màu với chữ chính. Phục hồi nền rồi vẽ lại cụm đầy đủ trong cùng khung. Bảo vệ chi tiết hình độc lập như dây, nếp rèm, vệt sáng và chấm chuyển động đã đối chiếu với nguồn. Chấm xác nhận là mảnh sót của ký hiệu cũ phải được xóa.
- Ca hồi quy bản KO có dòng “이제 손가락을 떼 봐” và dấu X đỏ. Đối chiếu nguồn để định vị đủ hai nét chéo, ghi màu đỏ, viền, kích thước và các khung dấu X xuất hiện. Khi nguồn có X, bản dựng phải có X hoàn chỉnh ở đúng mốc; khi nguồn tắt X, không được sót chấm đỏ. Soát toàn bộ thời gian xuất hiện và mỗi khung ngay trước/sau, ở từng ngôn ngữ xuất.
- Chỉ báo đạt khi đối chiếu đủ thành phần của cụm, hình nền còn nguyên chi tiết cần giữ và không còn chữ cũ hay mảnh nét cũ quanh ký hiệu. Ghi khung và thành phần lỗi nếu kiểm tra chưa đạt.

## Nhãn giống nhau ở nhiều vị trí

- Cảnh minh họa cơ nâng có ba nhãn OWN khác vị trí, bật lần lượt. Một mục OCR hoặc một bản dịch chỉ xác nhận nội dung cho đúng một vị trí. Đối chiếu nguồn lấy hộp và thời điểm riêng cho từng nhãn bị bỏ sót, đưa các vị trí thiếu vào dòng bổ sung, kể cả khi cùng chuỗi.
- Giữ mặt nạ chữ tách khỏi vòng xanh, dây và ròng rọc. Kiểm đúng ba vị trí cùng một lúc ở 23,35 giây trong ca hồi quy, rồi soát từng lần nhãn bật/tắt. EN giữ nhãn gốc; VI, KO, TH và JA cần thay ở cả ba vị trí.

## Biển chữ lúc camera lia và mốc đổi câu (1.2.8)

- Máy đọc chữ chỉ lấy mẫu 3 lần/giây, nên khi camera lia nhanh một biển chữ bị tách thành nhiều dòng rời (hộp dời xa giữa hai lần đọc). Lúc xuất, Xưởng gộp các dòng cùng chữ, cỡ hộp gần như giữ nguyên (0,75–1,33) và nối tiếp nhau (dòng sau bắt đầu trong khoảng −0,2…+0,4 s quanh lúc dòng trước tắt) thành một dòng di chuyển. Dòng cùng chữ nhưng hiện cùng lúc ở chỗ khác (nhãn OWN) không được gộp.
- Khi bám chữ theo từng khung, vùng tìm nới theo quãng dời giữa hai lần đọc kề nhau; ngoài thời gian đọc được thì phải khớp mẫu mực ≥ 0,72 mới xóa và vẽ.
- Khi hai dòng chiếm cùng chỗ, dòng bắt đầu sau thắng ngay từ khung nó bắt đầu: không bám chữ cũ sang chữ mới, không vẽ câu cũ đè lên câu mới.
- Ca hồi quy (clip "1 OF YOUR 5 FINGERS"): khung 474–500 biển "YOUR FOREARM" phải được dịch suốt lúc lia; khung 636 phải ra câu "ITS TENDON IS TIED…" đã dịch, không còn câu cũ hay mảnh chữ "T", "E" ở hai bên.

### Số thứ tự, dấu đúng/sai và chi tiết sát chữ

- Tách và đo riêng số thứ tự, dấu câu và từng biểu tượng cạnh dòng theo nét có màu và viền trên nguồn. Khi cả cụm được địa phương hóa, xóa và dựng lại tất cả các thành phần trong cùng lượt, kể cả số dùng chung. Dùng kích thước nguồn từng thành phần ở độ phân giải xuất. Không để bộ chọn font tự phóng to số hoặc dùng cỡ của từ bên cạnh làm cỡ dấu.
- Với biểu tượng pixel đặc thù, dựng lại từ mặt nạ nét và viền đã đo hoặc tách sprite nguồn rồi ghép lại theo đúng kích thước. Dấu đúng/sai gắn với câu đi theo chữ đích. Dấu đánh trạng thái trên vật thể giữ đúng điểm neo của vật thể. Không để một chấm màu hoặc nét rời thay cho biểu tượng.
- Đối chiếu nền dưới chữ với khung sạch của cùng góc máy. Nếu mất một đoạn dây, viền, họa tiết hoặc vệt sáng, phục hồi chi tiết trước khi vẽ chữ. Soát sự liên tục của nét ngay hai phía của vùng xóa. Nền bị bệt hoặc hình còn bóng chữ phải sửa trước khi báo đạt.
- Ca hồi quy video ngón tay, ở 720 × 1280 và 24 fps: bước 3 bắt đầu khung 264. Dấu ✓ cạnh câu bật tại 288, 312, 336 theo từng nhãn. Dấu X đỏ cạnh “RING FINGERS” bật ở khung 386, tắt khi chuyển cảnh. Mặt nét số 3 và dấu X đều cao 28 px, dấu X rộng 20 px. Soát từng khung quanh các mốc và kiểm riêng dấu X trên cơ cấu vì đó là một hình khác.
