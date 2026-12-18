# Free Code Signing Setup with SignPath Foundation

This repository is pre-configured with `.github/workflows/release.yml`, `LICENSE` (`MIT`), `.gitignore`, and the `README.md` attribution required by the **SignPath Foundation** open-source program.

## 1. Publish to a Public GitHub Repository
1. Push this project to a public GitHub repository (`.gitignore` excludes `.venv/`, `build/`, and `dist/`).
2. Make sure **Two-Factor Authentication (2FA)** is enabled on your GitHub account.

## 2. Apply to SignPath Foundation
1. Apply at **https://signpath.org** for the free **Open Source** tier using your public GitHub repository URL.
2. Once approved, open your SignPath dashboard and install the **SignPath GitHub App** on your repository.

## 3. Configure Project, Artifact Configs & Policy in SignPath
In SignPath:
1. Create a **Project** with slug: `sreenil-pixel` (linked to your GitHub repo).
2. Create a **Signing Policy** with slug: `release-signing` (set Trusted Build System to **GitHub Actions** on `windows-latest`, and restrict triggers to release tags `v*` or `main`).
3. Create **two Artifact Configurations** (both type **ZIP Archive**, since GitHub Actions wraps uploaded artifacts in `.zip`):
   - `executable` — signs `SreenilPixel.exe`
   - `installer` — signs `SreenilPixel-Setup-*-win64.exe`

## 4. Add GitHub Actions Secrets & Variables
In GitHub → **Settings → Secrets and variables → Actions**:
- **Secrets tab:**
  - `SIGNPATH_API_TOKEN` = API token from your SignPath user profile
- **Variables tab:**
  - `SIGNPATH_ORGANIZATION_ID` = Your SignPath Organization UUID
  - *(Optional)* `SIGNPATH_PROJECT_SLUG` = `sreenil-pixel` (default)
  - *(Optional)* `SIGNPATH_POLICY_SLUG` = `release-signing` (default)

## 5. Trigger a Signed Production Release
Push a version tag matching `v*`:
```powershell
git tag v1.0.0
git push origin v1.0.0
```
GitHub Actions will:
1. Build and smoke-test `SreenilPixel.exe`
2. Sign `SreenilPixel.exe` via SignPath
3. Build `SreenilPixel-1.0.0-win64-portable.zip` and `SreenilPixel-Setup-1.0.0-win64.exe`
4. Sign `SreenilPixel-Setup-1.0.0-win64.exe` via SignPath
5. Publish both signed files to the GitHub Release for that tag.
