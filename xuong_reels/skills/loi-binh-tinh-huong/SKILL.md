---
name: loi-binh-tinh-huong
description: Viết lời bình tiếng Việt cho VieNeu trong Xưởng Reels, gắn tình huống, câu đố và câu hỏi với chi tiết thật của từng clip.
---

# Lời bình tình huống cho Xưởng Reels

- Chọn một chi tiết thấy hoặc nghe được trong clip. Tưởng tượng một tình huống đời thường mà người xem có thể gặp chi tiết đó. Dùng ngôi bạn hoặc mình, giọng trò chuyện và câu ngắn.
- Mở ngay khi video bắt đầu bằng một câu ngắn gắn với tình huống, như câu đố hoặc lời mời thử một việc. Nói xong thì nhường chỗ cho âm thanh gốc. Chỉ thêm một câu ở giữa nếu giúp người xem hiểu thêm, rồi chừa cuối clip cho nút Theo dõi. Chọn bối cảnh khác nhau theo từng chủ đề. Cánh đồng tối hè chỉ là ví dụ dành cho video con dế.
- Phải bám dữ kiện của nguồn. Nếu thiếu thông tin, đặt tình huống giả định bằng từ như “nếu” hoặc “thử”. Tránh đọc lại phụ đề và tránh nói đáp án trước khi phần đếm hoặc thử nghiệm kết thúc.
- Đánh dấu các đoạn cần để tiếng gốc đứng riêng, ví dụ đoạn đếm tiếng dế, lời thoại gốc, hiệu ứng giải thích và điểm nối vòng lặp. Căn lời bình tránh các khoảng đó. Nếu đoạn an toàn ngắn, rút câu hoặc giảm số đoạn.
- Viết số và đơn vị theo lời đọc tự nhiên cho VieNeu. Mỗi đoạn có thời điểm bắt đầu, thời hạn kết thúc và đúng phần văn bản cần đọc. Chừa ít nhất 0,7 giây cuối cho điểm lặp. Khi phối, chỉ hạ nền trong vùng lời đọc và kiểm độ dài âm thanh được tạo thực tế trước khi ghép.
- Ví dụ với con dế, hỏi «Nghe tiếng dế, đoán nhiệt độ.» ngay khi vào clip. Sau đó để người xem nghe dế và bộ đếm. Dành đoạn cuối cho nút Theo dõi và một tiếng ting ngay khi con trỏ bấm.

## Bắt buộc từ 1.1.2 (người dùng xác nhận lỗi "chỉ có lời đầu, thiếu lời cuối")

- Bản VI luôn có **đúng 2 câu**: câu mở trong 0–1,63 s và **câu cuối** trong 25,75–28,38 s (kết thúc trước tiếng ting 28,5 s ≥ 0,1 s), ~10 âm tiết, hỏi người xem + mời theo dõi kênh. Ví dụ con dế: «Ở chỗ bạn bao nhiêu độ? Theo dõi Pivolto nhé.»
- Với mẫu đã đo (con dế), Xưởng **tự áp** câu mở cố định «Nghe tiếng dế, đoán nhiệt độ.» và đoạn giữ tiếng gốc 2,05–14,55 s; bỏ `giu_tieng_goc` Codex tự khai (lượt thật 17/12 Codex khai 1,4–28,5 s làm Xưởng bỏ cả hai câu).
- Tên kênh đọc theo bảng `loi_binh.PHAT_AM` (Pivolto → "Pi vôn tô"). Whisper không đo chắc được tên tự đặt: cần người nghe xác nhận.
- Kiểm bằng Whisper trên bản đã ghép: câu mở có chữ "độ" (không "đột"), câu cuối nằm trước 28,5 s, và `loi_binh_vi.json` có 2 đoạn. Thiếu câu → nhật ký ghi "CẢNH BÁO: bản VI chỉ có N/2 câu".
- **VieNeu không tất định:** cùng câu, mỗi lần tạo cho âm khác nhau (17/12: VI `_02` ASR đúng "dế", `_03` cùng hình nhưng ASR nghe "giấy"). Sau mỗi lần tạo lại bản VI, kiểm câu đầu bằng Whisper sau khi tách nền. Bản đã đạt thì giữ, không chạy lại ngẫu nhiên để "cầu may".

## Luồng chung (1.2.0, `loi_binh.moc_doc`)
- Codex trả đúng 2 câu (mở + kết). Xưởng không bỏ câu vì chồng đoạn giữ tiếng: câu mở đặt trong chỗ trống đầu tiên bắt đầu trước max(3 s, 25 % clip), câu kết đặt trong chỗ trống cuối cùng và **kết thúc trước tiếng ting − 0,12 s** và trước đuôi lặp; không có chỗ thì câu bắt buộc thắng đoạn giữ tiếng (đoạn đó bị cắt, ghi trong `giu_tieng_goc` của báo cáo). Đuôi lặp + 10 khung sạch không bao giờ có lời.
- Câu dài hơn chỗ > 1,2×: nới khoảng (câu kết lùi về trước, câu mở kéo dài) thay vì bỏ; tốc độ nén tối đa 1,4×.
- Báo cáo `loi_binh_vi.json` ghi "vai": "mo"/"ket"; nhật ký cảnh báo nếu ít hơn 2 câu.

## Câu nói dễ nghe và giọng đọc đúng ngôn ngữ

- Mỗi bản bật Bình luận có đúng hai câu đọc theo đúng tiếng của bản đó. Mở bằng một lời mời hoặc câu hỏi nghe hiểu ngay; kết gọn và chừa tiếng gốc, tiếng ting và điểm lặp. Clip thử động tác ngón tay dùng câu VI “Bạn làm được động tác này không?”. Tránh ví von như “qua ải” và tránh câu dài phải đọc gấp.
- Lời của từng ngôn ngữ do Codex viết theo cách nói tự nhiên của tiếng đích, không dùng bản VI để đọc ở các bản khác. VietNeu/VieNeu dùng cho VI; EN, KO, TH và JA chọn giọng tương ứng. Nghe mẫu hai câu, so với kịch bản và soát âm cuối trước khi công bố hoàn tất.
- Lấy độ dài tiếng đọc thật để đối chiếu đoạn an toàn. Nếu câu không vừa, ưu tiên viết lại ngắn hơn; không cắt âm tiết hoặc để một bản xuất thiếu câu mà báo đạt.
