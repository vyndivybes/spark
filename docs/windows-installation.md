# Installing SPARK on another Windows PC

Install Git, Node.js 22 or newer, and Python 3.12. Clone the source, then run `powershell -NoProfile -ExecutionPolicy Bypass -File .\start-spark.ps1` from the checkout. The launcher installs the pinned vendor submodules and local runtime dependencies.

Use `.env.example` as the configuration reference. Put provider credentials in `backend/.env` on the destination PC. When transferring existing credentials, exchange them through a password manager or an encrypted file kept outside Git. Review machine-specific paths and local service addresses before using transferred settings.

Reauthorize OAuth integrations and relink accounts such as WhatsApp on the destination. Windows-protected credentials and recovery snapshots are bound to the source Windows environment. Enroll a new facial reference on the destination if needed.

Confirm that `http://127.0.0.1:8000/status` responds, then test voice and each integration you use from the desktop app. Run `npm.cmd test` and `npm.cmd run build` when validating the source checkout.

## Reinstalling Windows on the same PC

Before reinstalling, store the source checkout or its Git bundle and any encrypted credential export on storage that survives the reinstall. Keep the decryption key separately. Test that you can decrypt the export before erasing Windows. Save any records you need through the relevant export tools. A Windows reinstall can make existing DPAPI-protected credentials and recovery archives unreadable even on the same hardware. Plan to reconnect those accounts after setup.
