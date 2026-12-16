"""Bảng màu, phông chữ và kích thước dùng chung. Đổi ở đây để chỉnh đồng loạt."""

MAU = {
    "nen": "#0E0F11",            # nền khu vực chính
    "nen_cot": "#17191D",        # nền thanh điều hướng và cột dự án
    "nen_the": "#1B1D20",        # nền thẻ video và ô nhập
    "vien": "#34373C",           # viền thẻ, đường phân cách
    "xanh": "#C7FA28",           # xanh chuối chủ đạo
    "xanh_re": "#D8FF65",        # xanh chuối khi rê chuột
    "nen_chon": "#3D4B1A",       # nền dòng dự án đang chọn
    "chu": "#F4F5F6",            # chữ chính
    "chu_phu": "#AEB2B8",        # chữ phụ, trạng thái "Chưa xử lý"
    "chu_tren_xanh": "#10120C",  # chữ trên nút nền xanh chuối
    "loi": "#FF6B5E",            # trạng thái lỗi
    "nen_re": "#24272B",         # nền nút tối khi rê chuột
    "nen_nav": "#222428",        # nền nút điều hướng chưa chọn
}

PHONG = "Arial"
# Kích thước âm = điểm ảnh (px). Chữ thường 14 px; tiêu đề lớn hơn để dễ đọc.
CHU = {
    "thuong": (PHONG, -14),
    "dam": (PHONG, -14, "bold"),
    "nho": (PHONG, -14),
    "nut": (PHONG, -14, "bold"),
    "nav": (PHONG, -14, "bold"),
    "tieu_de_the": (PHONG, -14, "bold"),
    "kenh": (PHONG, -20, "bold"),
    "tieu_de": (PHONG, -18, "bold"),
    "lon": (PHONG, -22, "bold"),
    "gach": (PHONG, -14, "underline"),
}

CAO = 32        # chiều cao nút và ô nhập (px)
BO = 8          # bán kính bo góc nút / ô nhập (px)
BO_KHUNG = 12   # bán kính bo góc thẻ và khung lớn (px)
