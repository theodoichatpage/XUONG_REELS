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
