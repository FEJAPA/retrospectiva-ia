<#
.SYNOPSIS
    Instala a skill retrospectiva-ia para vários agentes de uma vez (Windows).

.DESCRIPTION
    A skill fica numa pasta só: ~/.agents/skills/retrospectiva-ia, que Codex, Gemini CLI e
    Copilot CLI já leem. Para os agentes que não leem essa pasta (Claude Code e Cursor), o script
    cria um atalho (junction, não precisa de administrador) apontando para ela.
    Pastas reais nunca são apagadas nem sobrescritas.

    Uso:
        powershell -ExecutionPolicy Bypass -File instalar.ps1
        powershell -ExecutionPolicy Bypass -File instalar.ps1 -Desinstalar

.PARAMETER Desinstalar
    Remove só os atalhos que apontam para a skill. A pasta da skill fica.

.PARAMETER Casa
    Pasta pessoal usada como base. Padrão: a sua ($HOME).
#>
param(
    [switch]$Desinstalar,
    [string]$Casa = $HOME
)

$ErrorActionPreference = 'Stop'
$Nome = 'retrospectiva-ia'
$Repo = 'https://github.com/FEJAPA/retrospectiva-ia.git'
$Canonica = Join-Path $Casa ".agents\skills\$Nome"

function Format-Caminho([string]$caminho) {
    return [System.IO.Path]::GetFullPath($caminho).TrimEnd('\').ToLowerInvariant()
}

function Get-Estado([string]$caminho) {
    # 'ausente', 'atalho-nosso', 'atalho-outro' ou 'pasta-real'
    $item = Get-Item -LiteralPath $caminho -Force -ErrorAction SilentlyContinue
    if ($null -eq $item) { return 'ausente' }
    if ($item.LinkType -eq 'Junction' -or $item.LinkType -eq 'SymbolicLink') {
        $alvo = @($item.Target)[0]
        if ($alvo -and (Format-Caminho $alvo) -eq (Format-Caminho $Canonica)) { return 'atalho-nosso' }
        return 'atalho-outro'
    }
    return 'pasta-real'
}

function Write-Linha([string]$agente, [string]$texto) {
    Write-Host ('  {0,-12} {1}' -f $agente, $texto)
}

# Agentes que leem ~/.agents/skills direto e agentes que precisam de atalho.
$Diretos = @(
    @{ Agente = 'Codex';       Base = '.codex' },
    @{ Agente = 'Gemini CLI';  Base = '.gemini' },
    @{ Agente = 'Copilot CLI'; Base = '.copilot' }
)
$ComAtalho = @(
    @{ Agente = 'Claude Code'; Base = '.claude'; Pasta = '.claude\skills' }
)
# O Cursor também lê ~/.claude/skills; só precisa do próprio atalho se não houver ~/.claude.
if (-not (Test-Path (Join-Path $Casa '.claude'))) {
    $ComAtalho += @{ Agente = 'Cursor'; Base = '.cursor'; Pasta = '.cursor\skills' }
}

if ($Desinstalar) {
    Write-Host "Removendo atalhos da skill $Nome..."
    foreach ($a in $ComAtalho) {
        $link = Join-Path (Join-Path $Casa $a.Pasta) $Nome
        if ((Get-Estado $link) -eq 'atalho-nosso') {
            [System.IO.Directory]::Delete($link, $false)  # apaga só o atalho, não o conteúdo
            Write-Linha $a.Agente "atalho removido ($link)"
        }
    }
    Write-Host "A pasta da skill continua em $Canonica. Apague-a à mão se não quiser mais."
    exit 0
}

# 1. Pasta única da skill
if (-not (Test-Path (Join-Path $Canonica 'SKILL.md'))) {
    if (Test-Path $Canonica) {
        Write-Error "$Canonica existe, mas não tem SKILL.md. Confira a pasta e rode de novo."
    }
    $aqui = $PSScriptRoot
    if ($aqui -and (Test-Path (Join-Path $aqui 'SKILL.md'))) {
        Write-Host "A skill está em $aqui, fora da pasta compartilhada."
        Write-Host "Mova a pasta para $Canonica e rode o instalador de lá."
        exit 1
    }
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        Write-Error 'O git não foi encontrado. Instale o git ou clone o repositório à mão.'
    }
    New-Item -ItemType Directory -Force -Path (Split-Path $Canonica) | Out-Null
    git clone --quiet $Repo $Canonica
    if ($LASTEXITCODE -ne 0) { Write-Error 'Falha ao clonar o repositório.' }
}
Write-Host "Skill em $Canonica"
Write-Host ''

# 2. Atalhos para quem não lê ~/.agents/skills
foreach ($a in $ComAtalho) {
    if (-not (Test-Path (Join-Path $Casa $a.Base))) {
        Write-Linha $a.Agente 'não instalado, pulado'
        continue
    }
    $pasta = Join-Path $Casa $a.Pasta
    $link = Join-Path $pasta $Nome
    switch (Get-Estado $link) {
        'atalho-nosso' { Write-Linha $a.Agente 'ok (atalho já existia)' }
        'ausente' {
            New-Item -ItemType Directory -Force -Path $pasta | Out-Null
            New-Item -ItemType Junction -Path $link -Target $Canonica | Out-Null
            Write-Linha $a.Agente "ok (atalho criado em $link)"
        }
        'atalho-outro' { Write-Linha $a.Agente "atenção: $link aponta para outra pasta; deixei como está" }
        'pasta-real' { Write-Linha $a.Agente "atenção: já existe uma cópia em $link; apague-a se quiser usar a versão compartilhada" }
    }
}

# 3. Agentes que já leem a pasta compartilhada
foreach ($a in $Diretos) {
    if (Test-Path (Join-Path $Casa $a.Base)) {
        Write-Linha $a.Agente 'ok (lê ~/.agents/skills)'
    } else {
        Write-Linha $a.Agente 'não instalado (funciona quando instalar)'
    }
}

# 4. Dependências
Write-Host ''
$faltando = @()
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { $faltando += 'Python 3.8+ (com numpy)' }
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { $faltando += 'Node.js 18+' }
if ($faltando.Count -gt 0) {
    Write-Host ('Falta instalar: ' + ($faltando -join ', ') + '. O agente pode ajudar com isso.')
}
Write-Host 'Pronto. Abra o agente e digite /retrospectiva-ia (ou peça "faz a minha retrospectiva").'
