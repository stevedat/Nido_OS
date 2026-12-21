# Hướng dẫn Kiểm tra, Sửa chữa & Cứu hộ NidoOS (`amd64` + `arm64`)

Tài liệu này mô tả đầy đủ 3 đường khôi phục hệ thống NidoOS:
1. Từ **NidoHub** khi desktop vẫn hoạt động bình thường.
2. Từ **TTY / SSH / Recovery Mode** qua công cụ dòng lệnh độc lập [`nido-recovery`](../packages/nido-desktop-settings/files/usr/bin/nido-recovery) khi NidoHub hoặc GNOME không mở được.
3. Từ **Live USB NidoOS (`amd64` hoặc `arm64`)** bằng `chroot` khi hệ điều hành không boot được.

---

## 1. Từ NidoHub (Desktop đang mở được)

Mở **NidoHub → Cài đặt → Kiểm tra & khôi phục** (hoặc chạy `nidohub --page recovery` / mở `nidohub://recovery`):
- **Kiểm tra máy:** tách riêng **Đạt**, **Cảnh báo**, **Lỗi**, và **Chưa kiểm tra** (ví dụ các bước cần quyền root hoặc kết nối mạng sẽ không bị gộp nhầm là Đạt).
- **Sửa cài đặt ứng dụng:** chạy **Xem kế hoạch** trước (chỉ đọc), sau đó bấm **Sửa cài đặt** để xác nhận quản trị viên. Hệ thống tự động hủy nếu kế hoạch sửa làm gỡ bỏ bất kỳ gói cốt lõi nào trong [`CORE_PROTECTION_MANIFEST.md`](./CORE_PROTECTION_MANIFEST.md).
- **Tạo bản sao lưu & Thử khôi phục:** đọc, băm và nén theo luồng (`stream 256 KiB`, RAM hữu hạn cho tệp lớn hơn RAM). Phạm vi bảo mật được tách bạch rõ ngay trên giao diện:
  - **Mặc định (nén gia tăng):** chỉ nén dữ liệu thành phần đã chọn với quyền riêng tư `0700`/`0600` (không phải bản sao lưu mã hóa toàn bộ).
  - **Mã hóa toàn bộ (`--encrypt-all`):** mã hóa **mọi** tệp tài liệu, cấu hình và danh sách ứng dụng bằng `AES-256-CBC + HMAC-SHA256` vào `objects-enc/` trước khi ghi xuống đĩa — **bắt buộc khuyến nghị** khi lưu ra USB/ổ ngoài (`exFAT`/`FAT32`) nơi hệ điều hành không áp dụng quyền `0700`/`0600` Unix. Lưu ý phần nội dung tệp và tùy chọn `sensitive.vault.enc` được mã hóa, còn `manifest.json` được giữ quyền `0600` dạng siêu dữ liệu (đường dẫn tương đối, kích thước, SHA-256) để kiểm tra và lập kế hoạch khôi phục offline.
  - **Kèm dữ liệu nhạy cảm (`--include-sensitive`):** đóng gói riêng `.nidoai/.env.local` và `account-profile.json` vào phần mã hóa mật khẩu (`sensitive.vault.enc`).

---

## 2. Từ TTY / SSH / Recovery Mode (Độc lập với NidoHub)

Nhấn `Ctrl+Alt+F3` (hoặc chọn **Advanced options → Recovery Mode** ở menu GRUB) rồi đăng nhập:

### Kiểm tra sức khỏe hệ thống
```bash
nido-recovery diagnose --json
# Hoặc kiểm tra kèm trạng thái mạng / APT (với quyền root):
sudo nido-recovery diagnose --online --apt --json
```

### Xem trước kế hoạch sửa gói và thực thi an toàn
```bash
# 1. Xem trước tác động (không thay đổi hệ thống):
nido-recovery repair-plan --json

# 2. Thực thi sửa lỗi cài đặt dang dở (tự chặn nếu có nguy cơ gỡ gói cốt lõi):
sudo nido-recovery repair-apply --yes

# 3. Xem nhật ký kiểm tra & sửa chữa gần nhất:
nido-recovery history --limit 10
```

### Sao lưu & khôi phục dữ liệu người dùng từ dòng lệnh
```bash
# 1. Sao lưu chuẩn theo luồng (chỉ nén với quyền 0700/0600; tự động loại trừ khóa cá nhân, token, .env, .ssh, .gnupg):
nido-recovery backup --dest /mnt/usb-backup --categories documents,nido_config,app_list --json

# 2. Sao lưu MÃ HÓA TOÀN BỘ tài liệu & cấu hình (khuyến nghị khi lưu ra USB / exFAT / FAT32):
nido-recovery backup --dest /mnt/usb-backup --categories documents,nido_config,app_list \
  --encrypt-all --include-sensitive --passphrase-file /run/user/$(id -u)/bak.pass --json

# 3. Kiểm tra tính toàn vẹn của từng blob theo luồng (truyền --passphrase-file nếu dùng --encrypt-all hoặc vault):
nido-recovery backup-verify --backup-dir /mnt/usb-backup/nido-backup --snapshot latest \
  --passphrase-file /run/user/$(id -u)/bak.pass --json

# 4. Khôi phục an toàn (mặc định tạo thư mục mới ~/NidoOS-Restored-<id>, kiểm tra toàn bộ blob & dung lượng trước khi ghi):
nido-recovery restore --backup-dir /mnt/usb-backup/nido-backup --snapshot latest \
  --passphrase-file /run/user/$(id -u)/bak.pass --verify --json

# 5. Khôi phục vào $HOME: mặc định TỪ CHỐI nếu có tệp trùng (--conflict-mode error);
# dùng --conflict-mode new-dir để tách ra thư mục con an toàn, hoặc --overwrite để ghi đè rõ ràng sau bước pre-flight:
nido-recovery restore --backup-dir /mnt/usb-backup/nido-backup --target-home "$HOME" \
  --conflict-mode new-dir --verify --json
nido-recovery restore --backup-dir /mnt/usb-backup/nido-backup --target-home "$HOME" \
  --overwrite --verify --json
```

---

## 3. Cứu hộ từ Live USB NidoOS (`chroot` cho ext4 + UEFI)

Khởi động từ USB cài đặt **NidoOS (`amd64` hoặc `arm64`)**, mở terminal và tìm phân vùng gốc + phân vùng EFI:

```bash
lsblk -f
```

Thay `/dev/nvme0n1p2` bằng phân vùng gốc `ext4` và `/dev/nvme0n1p1` bằng phân vùng EFI `vfat` của bạn:

```bash
sudo mkdir -p /mnt/nido-sys
sudo mount /dev/nvme0n1p2 /mnt/nido-sys
sudo mount /dev/nvme0n1p1 /mnt/nido-sys/boot/efi

for d in /dev /dev/pts /proc /sys /run; do
  sudo mount --bind "$d" "/mnt/nido-sys${d}"
done
sudo cp /etc/resolv.conf /mnt/nido-sys/etc/resolv.conf
```

Vào môi trường `chroot` để kiểm tra và sửa gói cốt lõi:

```bash
sudo chroot /mnt/nido-sys /bin/bash
```

Bên trong `chroot`:

```bash
# 1. Kiểm tra & hoàn tất gói bị gián đoạn giữa chừng:
nido-recovery repair-plan --json
nido-recovery repair-apply --yes

# 2. (Nếu gói Hub / Settings bị thiếu tệp) Cài lại sạch từ kho APT:
apt-get update
apt-get install --reinstall -y nido-desktop-settings nido-hub nido-desktop

# 3. Kiểm tra lại toàn bộ hệ thống & bootloader (nếu vừa sửa kernel/GRUB):
nido-doctor
# Nếu GRUB bị hỏng: update-initramfs -u && update-grub
exit
```

Tháo gắn sạch trước khi khởi động lại:

```bash
for d in /run /sys /proc /dev/pts /dev; do
  sudo umount "/mnt/nido-sys${d}"
done
sudo umount /mnt/nido-sys/boot/efi
sudo umount /mnt/nido-sys
sudo reboot
```

---

## 4. Ranh giới bảo mật & Chính sách tổ chức

- Thao tác `restore` **không bao giờ** ghi đè tệp chính sách quản trị do root quản lý dưới `/etc/ubuntu-nido/`.
- Khi máy đang bị khóa AI bởi tổ chức (`managed-policy.json` ở chế độ `disabled` / `managed-proxy`, `Exam Mode`, marker `/etc/ubuntu-nido/ai-disabled`, hoặc tệp policy lỗi/không đọc được), `nido-recovery restore` **tự động bỏ qua** `.config/ubuntu-nido/ai-policy.json` và `.nidoai/.env.local` để bản backup cũ từ máy cá nhân không thể bật lại AI trái phép.
- Mọi bản sao lưu chứa dữ liệu nhạy cảm (`--include-sensitive`) bắt buộc dùng mật khẩu dài tối thiểu 8 ký tự (truyền qua `--passphrase-fd` hoặc `--passphrase-file`), mã hóa AES-256-CBC PBKDF2 + thẻ xác thực HMAC-SHA256 trước khi ghi xuống đĩa.

---

## 5. Thử nghiệm Snapshot & Rollback Btrfs (Pilot VM mới — Opt-in)

> **Trạng thái:** Chỉ thử nghiệm trên **máy ảo cài mới (`amd64` + `arm64`)** có bố cục subvolume Btrfs chuẩn (`@`, `@home`, `@snapshots`). Toàn bộ hệ thống cài `ext4` hiện tại **giữ nguyên không đổi**.

- Tài liệu thiết kế và quy trình cứu hộ chi tiết: [`BTRFS_SNAPSHOT_DESIGN.md`](./BTRFS_SNAPSHOT_DESIGN.md).
- Kiểm tra trạng thái tương thích trên máy hiện tại (chỉ đọc):
  ```bash
  nido-snapshot status --json
  ```
- Quy tắc an toàn bắt buộc:
  1. Snapshot trên **cùng ổ đĩa vật lý** **không thay thế** bản sao lưu ngoài bằng `nido-recovery backup`.
  2. Thư mục `/home` (`@home`) được tách khỏi `@` nên rollback hệ điều hành **không xóa tài liệu hay tài khoản cá nhân**.
  3. Ngay sau khi khởi động lại từ bản rollback Btrfs, bắt buộc chạy `sudo nido-snapshot post-rollback-apt-check --apply` trước khi nâng cấp `apt` tiếp.
