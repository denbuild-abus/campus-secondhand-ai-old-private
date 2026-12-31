# 本地开发一键启动：MySQL(3306) -> ai-service(8000) -> backend(8080) -> frontend(5173)
# 用法：
#   pwsh -File scripts\start-dev.ps1            # 启动全部（已跑的跳过）
#   pwsh -File scripts\start-dev.ps1 -Build     # 先 mvn package 再启动后端
#   pwsh -File scripts\start-dev.ps1 -Stop      # 停掉 frontend / backend / ai-service（MySQL 保持运行）
# 工具路径可用环境变量覆盖：MYSQL_HOME / PYTHON_EXE / JAVA_EXE / MVN_CMD / NPM_CMD / DEV_LOG_DIR
param([switch]$Stop, [switch]$Build)

$ErrorActionPreference = "Stop"
$Root      = Split-Path -Parent $PSScriptRoot
$LogDir    = if ($env:DEV_LOG_DIR) { $env:DEV_LOG_DIR } else { "C:\tools\logs" }
$MysqlHome = if ($env:MYSQL_HOME)  { $env:MYSQL_HOME }  else { "C:\tools\mysql-8.0.44-winx64" }
$MysqlData = "C:\tools\mysql-data"
$PythonExe = if ($env:PYTHON_EXE)  { $env:PYTHON_EXE }  else { "C:\Users\pc\anaconda3\python.exe" }
$JavaExe   = if ($env:JAVA_EXE)    { $env:JAVA_EXE }    else { "C:\Program Files\Java\jdk-21.0.10\bin\java.exe" }
$MvnCmd    = if ($env:MVN_CMD)     { $env:MVN_CMD }     else { "C:\tools\apache-maven-3.9.16\bin\mvn.cmd" }
$NpmCmd    = if ($env:NPM_CMD)     { $env:NPM_CMD }     else { "npm.cmd" }
$MvnCfg    = "C:\tools\maven-settings.xml"
$DbName    = "secondhand_ai"
$DbUser    = "root"
$DbPwd     = if ($env:DB_PASSWORD) { $env:DB_PASSWORD } else { "secondhand_dev_pwd" }

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

function Test-Port([int]$Port) {
    try {
        $c = New-Object System.Net.Sockets.TcpClient
        $c.Connect("127.0.0.1", $Port); $c.Close(); return $true
    } catch { return $false }
}

function Stop-ByPidFile([string]$PidFile, [string]$Label) {
    if (Test-Path $PidFile) {
        $procId = (Get-Content $PidFile -ErrorAction SilentlyContinue | Select-Object -First 1)
        if ($procId -and (Get-Process -Id ([int]$procId) -ErrorAction SilentlyContinue)) {
            # /T 连同子进程一起结束（npm.cmd -> node -> vite）
            & taskkill.exe /PID ([int]$procId) /T /F 2>&1 | Out-Null
            if ($LASTEXITCODE -ne 0) { Stop-Process -Id ([int]$procId) -Force -ErrorAction SilentlyContinue }
            Write-Host "已停止 $Label (pid=$procId)"
        }
        Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
    }
}

function Wait-Http([string]$Url, [int]$Seconds, [string]$Label) {
    for ($i = 0; $i -lt $Seconds; $i++) {
        try { Invoke-RestMethod $Url -TimeoutSec 2 | Out-Null; return $true } catch { Start-Sleep -Seconds 1 }
    }
    Write-Host "[超时] $Label 未就绪：$Url（查看 $LogDir 下日志）"
    return $false
}

if ($Stop) {
    Stop-ByPidFile "$LogDir\frontend.pid" "frontend"
    Stop-ByPidFile "$LogDir\backend.pid"  "backend"
    Stop-ByPidFile "$LogDir\ai.pid"       "ai-service"
    Write-Host "MySQL 仍在运行；如需停止：$MysqlHome\bin\mysqladmin.exe -u root -p shutdown"
    return
}

Write-Host "项目目录: $Root"

# ---------- 1. MySQL ----------
if (-not (Test-Port 3306)) {
    Write-Host "[1/4] 启动 MySQL ..."
    $mysqld = Join-Path $MysqlHome "bin\mysqld.exe"
    if (-not (Test-Path $mysqld)) { throw "未找到 mysqld：$mysqld（请用 MYSQL_HOME 指定 MySQL 解压目录）" }
    Start-Process -FilePath $mysqld -ArgumentList "--defaults-file=`"$MysqlHome\my.ini`"" `
        -RedirectStandardOutput "$LogDir\mysql.log" -RedirectStandardError "$LogDir\mysql.err.log" -WindowStyle Hidden | Out-Null
    $ok = $false
    for ($i = 0; $i -lt 30; $i++) { Start-Sleep -Seconds 1; if (Test-Port 3306) { $ok = $true; break } }
    if (-not $ok) { throw "MySQL 3306 未起来，见 $LogDir\mysql.err.log" }
}
Write-Host "[1/4] MySQL OK (127.0.0.1:3306, 库 $DbName)"

# ---------- 2. ai-service ----------
if (-not (Test-Port 8000)) {
    Write-Host "[2/4] 启动 ai-service ..."
    $p = Start-Process -FilePath $PythonExe -ArgumentList "-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8000" `
        -WorkingDirectory "$Root\ai-service" -RedirectStandardOutput "$LogDir\ai-service.log" `
        -RedirectStandardError "$LogDir\ai-service.err.log" -PassThru -WindowStyle Hidden
    $p.Id | Out-File "$LogDir\ai.pid" -Encoding ascii
}
if (Wait-Http "http://127.0.0.1:8000/internal/health" 40 "ai-service") {
    $h = Invoke-RestMethod "http://127.0.0.1:8000/internal/health"
    Write-Host ("[2/4] ai-service OK (8000, clipMockMode=$($h.clipMockMode), vectorCount=$($h.vectorCount))")
} else { exit 1 }

# ---------- 3. backend ----------
$Jar = "$Root\backend\target\secondhand-backend-1.0.0.jar"
if ($Build -or -not (Test-Path $Jar)) {
    Write-Host "[3/4] 编译打包 backend ..."
    $env:MAVEN_OPTS = "-Dfile.encoding=UTF-8"
    & $MvnCmd -s $MvnCfg -f "$Root\backend\pom.xml" -B -q -DskipTests package
    if ($LASTEXITCODE -ne 0) { throw "mvn package 失败" }
}
if (-not (Test-Port 8080)) {
    Write-Host "[3/4] 启动 backend ..."
    $p = Start-Process -FilePath $JavaExe -ArgumentList "-Dfile.encoding=UTF-8","-jar","target\secondhand-backend-1.0.0.jar" `
        -WorkingDirectory "$Root\backend" -RedirectStandardOutput "$LogDir\backend.log" `
        -RedirectStandardError "$LogDir\backend.err.log" -PassThru -WindowStyle Hidden
    $p.Id | Out-File "$LogDir\backend.pid" -Encoding ascii
}
if (Wait-Http "http://127.0.0.1:8080/api/categories" 90 "backend") {
    $c = (Invoke-RestMethod "http://127.0.0.1:8080/api/categories").data
    Write-Host ("[3/4] backend OK (8080, 分类数=$($c.Count))")
} else { exit 1 }

# ---------- 4. frontend (Vite dev server) ----------
$FeDir = "$Root\frontend"
if (-not (Test-Path "$FeDir\node_modules")) {
    Write-Host "[4/4] 安装前端依赖 (npm install) ..."
    Push-Location $FeDir
    try {
        & $NpmCmd install
        if ($LASTEXITCODE -ne 0) { throw "npm install 失败" }
    } finally { Pop-Location }
}
if (-not (Test-Port 5173)) {
    Write-Host "[4/4] 启动 frontend ..."
    $p = Start-Process -FilePath "cmd.exe" -ArgumentList "/c","$NpmCmd run dev" `
        -WorkingDirectory $FeDir -RedirectStandardOutput "$LogDir\frontend.log" `
        -RedirectStandardError "$LogDir\frontend.err.log" -PassThru -WindowStyle Hidden
    $p.Id | Out-File "$LogDir\frontend.pid" -Encoding ascii
}
$feOk = $false
for ($i = 0; $i -lt 40; $i++) { if (Test-Port 5173) { $feOk = $true; break }; Start-Sleep -Seconds 1 }
if ($feOk) { Write-Host "[4/4] frontend OK (5173, Vite dev server，/api 与 /uploads 已代理到 8080)" }
else { Write-Host "[超时] frontend 5173 未就绪，见 $LogDir\frontend.log / frontend.err.log"; exit 1 }

Write-Host ""
Write-Host "全部就绪："
Write-Host "  前端首页     http://127.0.0.1:5173  （演示账号 student / buyer，密码 123456）"
Write-Host "  ai-service  http://127.0.0.1:8000/docs"
Write-Host "  backend     http://127.0.0.1:8080/api/products?page=1&size=10"
Write-Host "  冒烟测试     & `"$PythonExe`" `"$Root\scripts\smoke-test.py`""
Write-Host "  前端 E2E     & `"$PythonExe`" `"$Root\scripts\frontend-e2e.py`""
Write-Host "日志目录     $LogDir  (backend.log / ai-service.log / frontend.log / mysql.log)"