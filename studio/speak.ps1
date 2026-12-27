param(
    [Parameter(Mandatory=$true)][string]$TextFile,
    [Parameter(Mandatory=$true)][string]$WaveFile,
    [string]$Language = 'en',
    [string]$VoiceName
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    if ($VoiceName) {
        $synth.SelectVoice($VoiceName)
    } else {
        $culture = [System.Globalization.CultureInfo]::GetCultureInfo($Language)
        $matches = @($synth.GetInstalledVoices() | Where-Object {
            $_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq $culture.TwoLetterISOLanguageName
        })
        if ($matches.Count -eq 0) { throw "No installed speech voice for $Language" }
        $synth.SelectVoice($matches[0].VoiceInfo.Name)
    }
    $text = [System.IO.File]::ReadAllText($TextFile, [System.Text.Encoding]::UTF8)
    $synth.SetOutputToWaveFile($WaveFile)
    $synth.Speak($text)
} finally {
    $synth.Dispose()
}
