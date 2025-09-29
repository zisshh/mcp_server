This repository expects two unpacked Chromium extensions for captcha solving:

- extensions/viboot/                # VIBoot helper (text/image captcha aid)
- extensions/capmonster-cloud/      # CapMonster Cloud reCAPTCHA solver

Do not zip these; load as unpacked. Each folder must contain a manifest.json at its root.

If these folders are not present, the automation falls back to the bundled copies in:

- captcha_solver/viboot-extension/2.1.15_0/
- captcha_solver/capmonster-extension/1.14.3_0/

You can also set CAPMONSTER_EXT_ID if the extension ID cannot be auto-detected.
