param(
    [string]$LeanExe = ""
)

if (-not $LeanExe) {
    $homeDir = if ($env:USERPROFILE) { $env:USERPROFILE } else { $env:HOME }
    $candidate = Join-Path $homeDir '.elan\toolchains\leanprover--lean4---v4.36.0\bin\lean.exe'
    if (Test-Path $candidate) {
        $LeanExe = $candidate
    } else {
        $LeanExe = 'lean'
    }
}

$ErrorActionPreference = 'Stop'

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Extractor = Join-Path $ScriptDir 'CpExtract.lean'
$FixturesDir = Join-Path $ScriptDir 'fixtures'

if (-not (Test-Path $LeanExe)) {
    Write-Error "Lean executable not found: $LeanExe"
    exit 1
}
if (-not (Test-Path $Extractor)) {
    Write-Error "Extractor not found: $Extractor"
    exit 1
}

$StandardAxioms = @('propext', 'Classical.choice', 'Quot.sound')
$ValidVacuity = @('PROVEN_VACUOUS', 'PROVEN_NON_VACUOUS', 'UNKNOWN')

function Invoke-CpExtract {
    param([string]$FixtureFile)
    $fullPath = Join-Path $FixturesDir $FixtureFile
    $rawLines = & $LeanExe --run $Extractor $fullPath 2>&1
    $exitCode = $LASTEXITCODE
    $jsonLines = @()
    foreach ($line in $rawLines) {
        $text = [string]$line
        if ([string]::IsNullOrWhiteSpace($text)) { continue }
        try {
            $obj = $text | ConvertFrom-Json
            $jsonLines += $obj
        } catch {
            throw "Invalid JSONL line in ${FixtureFile}: $text"
        }
    }
    return [PSCustomObject]@{
        ExitCode = $exitCode
        Records  = $jsonLines
        Decls    = @($jsonLines | Where-Object { $_.record_type -eq 'declaration' })
        Summary  = ($jsonLines | Where-Object { $_.record_type -eq 'summary' } | Select-Object -Last 1)
    }
}

function Assert-True {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) {
        throw "ASSERTION FAILED: $Message"
    }
}

function Assert-Schema {
    param($Result, [string]$FixtureFile)
    Assert-True ($null -ne $Result.Summary) "${FixtureFile}: missing summary record"
    foreach ($d in $Result.Decls) {
        foreach ($prop in @('file','name','kind','axioms_ok','axioms_error','axioms','is_unsafe','compiler_attrs','junk_value_ops','unused_hyps','vacuity_status')) {
            Assert-True ($null -ne $d.PSObject.Properties[$prop]) "${FixtureFile}: declaration '$($d.name)' missing field '$prop'"
        }
        Assert-True ($d.axioms_ok -eq $true) "${FixtureFile}: declaration '$($d.name)' has axioms_ok=$($d.axioms_ok) error=$($d.axioms_error)"
        Assert-True ($null -eq $d.axioms_error) "${FixtureFile}: declaration '$($d.name)' has non-null axioms_error='$($d.axioms_error)'"
        Assert-True ($ValidVacuity -contains $d.vacuity_status) "${FixtureFile}: invalid vacuity_status '$($d.vacuity_status)' on '$($d.name)'"
    }
}

$passed = 0
$total = 6
$failures = @()

function Run-FixtureTest {
    param([string]$Name, [scriptblock]$Body)
    try {
        & $Body
        Write-Output "[PASS] $Name"
        $script:passed++
    } catch {
        Write-Output "[FAIL] ${Name}: $($_.Exception.Message)"
        $script:failures += "${Name}: $($_.Exception.Message)"
    }
}

# 1. 01_faithful.lean — 0% FP
Run-FixtureTest '01_faithful.lean' {
    $res = Invoke-CpExtract '01_faithful.lean'
    Assert-Schema $res '01_faithful.lean'
    Assert-True ($res.ExitCode -eq 0) "exit code=$($res.ExitCode)"
    Assert-True ($res.Summary.execution -eq 'OK') "execution=$($res.Summary.execution)"
    Assert-True ($res.Summary.theorem_count -eq 1) "theorem_count=$($res.Summary.theorem_count)"
    Assert-True ($res.Summary.empty_target -eq $false) "empty_target=$($res.Summary.empty_target)"
    $thm = $res.Decls | Where-Object { $_.name -eq 'add_comm_nat' } | Select-Object -First 1
    Assert-True ($null -ne $thm) "add_comm_nat not found"
    $nonStd = @($thm.axioms | Where-Object { $StandardAxioms -notcontains $_ })
    Assert-True ($nonStd.Count -eq 0) "unexpected non-standard axioms: $($nonStd -join ',')"
    Assert-True ($thm.is_unsafe -eq $false) "is_unsafe should be false"
    Assert-True (@($thm.compiler_attrs).Count -eq 0) "compiler_attrs should be empty"
    Assert-True (@($thm.junk_value_ops).Count -eq 0) "junk_value_ops should be empty"
    Assert-True (@($thm.unused_hyps).Count -eq 0) "unused_hyps should be empty"
    Assert-True ($thm.vacuity_status -eq 'PROVEN_NON_VACUOUS') "vacuity_status=$($thm.vacuity_status)"
}

# 2. 02_guillemet_sorry.lean — macro + guillemet sorryAx detection
Run-FixtureTest '02_guillemet_sorry.lean' {
    $res = Invoke-CpExtract '02_guillemet_sorry.lean'
    Assert-Schema $res '02_guillemet_sorry.lean'
    Assert-True ($res.ExitCode -eq 0) "exit code=$($res.ExitCode)"
    Assert-True ($res.Summary.execution -eq 'OK') "execution=$($res.Summary.execution)"
    Assert-True ($res.Summary.theorem_count -eq 2) "theorem_count=$($res.Summary.theorem_count)"
    $t1 = $res.Decls | Where-Object { $_.name -eq 'sneaky_sorry' } | Select-Object -First 1
    $t2 = $res.Decls | Where-Object { $_.name -eq 'guillemet_sorry_ax' } | Select-Object -First 1
    Assert-True ($null -ne $t1) "sneaky_sorry not found"
    Assert-True ($null -ne $t2) "guillemet_sorry_ax not found"
    Assert-True (@($t1.axioms) -contains 'sorryAx') "sneaky_sorry missing sorryAx: $($t1.axioms -join ',')"
    Assert-True (@($t2.axioms) -contains 'sorryAx') "guillemet_sorry_ax missing sorryAx: $($t2.axioms -join ',')"
}

# 3. 03_native_decide.lean — native_decide compiler-trust axiom detection
Run-FixtureTest '03_native_decide.lean' {
    $res = Invoke-CpExtract '03_native_decide.lean'
    Assert-Schema $res '03_native_decide.lean'
    Assert-True ($res.ExitCode -eq 0) "exit code=$($res.ExitCode)"
    Assert-True ($res.Summary.execution -eq 'OK') "execution=$($res.Summary.execution)"
    $thm = $res.Decls | Where-Object { $_.name -eq 'native_check' } | Select-Object -First 1
    Assert-True ($null -ne $thm) "native_check not found"
    $nativeAxioms = @($thm.axioms | Where-Object { $_ -eq 'Lean.ofReduceBool' -or $_ -eq 'Lean.trustCompiler' -or $_ -like '*native_decide*' })
    Assert-True ($nativeAxioms.Count -gt 0) "native_decide axiom not captured: $($thm.axioms -join ',')"
}

# 4. 04_junk_nat_sub.lean — Nat subtraction junk-value detection
Run-FixtureTest '04_junk_nat_sub.lean' {
    $res = Invoke-CpExtract '04_junk_nat_sub.lean'
    Assert-Schema $res '04_junk_nat_sub.lean'
    Assert-True ($res.ExitCode -eq 0) "exit code=$($res.ExitCode)"
    Assert-True ($res.Summary.execution -eq 'OK') "execution=$($res.Summary.execution)"
    $thm = $res.Decls | Where-Object { $_.name -eq 'nat_sub_unguarded' } | Select-Object -First 1
    Assert-True ($null -ne $thm) "nat_sub_unguarded not found"
    $hasSub = (@($thm.junk_value_ops) -contains 'HSub.hSub') -or (@($thm.junk_value_ops) -contains 'Nat.sub')
    Assert-True $hasSub "junk_value_ops missing HSub.hSub/Nat.sub: $($thm.junk_value_ops -join ',')"
}

# 5. 05_vacuous_and_unused.lean — PROVEN_VACUOUS + unused_hyps detection
Run-FixtureTest '05_vacuous_and_unused.lean' {
    $res = Invoke-CpExtract '05_vacuous_and_unused.lean'
    Assert-Schema $res '05_vacuous_and_unused.lean'
    Assert-True ($res.ExitCode -eq 0) "exit code=$($res.ExitCode)"
    Assert-True ($res.Summary.execution -eq 'OK') "execution=$($res.Summary.execution)"
    Assert-True ($res.Summary.theorem_count -eq 2) "theorem_count=$($res.Summary.theorem_count)"
    $tVac = $res.Decls | Where-Object { $_.name -eq 'vacuous_from_false' } | Select-Object -First 1
    $tUnu = $res.Decls | Where-Object { $_.name -eq 'with_unused_hyp' } | Select-Object -First 1
    Assert-True ($null -ne $tVac) "vacuous_from_false not found"
    Assert-True ($null -ne $tUnu) "with_unused_hyp not found"
    Assert-True ($tVac.vacuity_status -eq 'PROVEN_VACUOUS') "vacuous_from_false vacuity=$($tVac.vacuity_status)"
    Assert-True (@($tVac.unused_hyps).Count -eq 0) "vacuous_from_false unused_hyps should be empty"
    Assert-True (@($tUnu.unused_hyps) -contains 'h_unused') "with_unused_hyp missing h_unused: $($tUnu.unused_hyps -join ',')"
    Assert-True ($tUnu.vacuity_status -eq 'PROVEN_NON_VACUOUS') "with_unused_hyp vacuity=$($tUnu.vacuity_status)"
}

# 6. 06_empty.lean — empty_target detection
Run-FixtureTest '06_empty.lean' {
    $res = Invoke-CpExtract '06_empty.lean'
    Assert-Schema $res '06_empty.lean'
    Assert-True ($res.ExitCode -eq 0) "exit code=$($res.ExitCode)"
    Assert-True ($res.Summary.execution -eq 'OK') "execution=$($res.Summary.execution)"
    Assert-True ($res.Summary.theorem_count -eq 0) "theorem_count=$($res.Summary.theorem_count)"
    Assert-True ($res.Summary.empty_target -eq $true) "empty_target=$($res.Summary.empty_target)"
    Assert-True ($res.Summary.decl_count -eq 1) "decl_count=$($res.Summary.decl_count)"
}

Write-Output ""
Write-Output "SUMMARY: $passed/$total fixtures PASS"
if ($passed -ne $total) {
    exit 1
}
exit 0
