
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$Text,

    [ValidateSet("hi-IN", "en-US")]
    [string]$Culture = "hi-IN"
)

$ErrorActionPreference = "Stop"


if ($Text.Length -gt 500) {
    throw "Speech text 500 characters se zyada nahi ho sakta."
}

if ([string]::IsNullOrWhiteSpace($Text)) {
    throw "Speech text empty nahi ho sakta."
}

$synth = $null

try {
    
    Add-Type -AssemblyName System.Speech

    $synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
    $voice = $synth.GetInstalledVoices() |
        Where-Object {
            $_.Enabled -and $_.VoiceInfo.Culture.Name -eq $Culture
        } |
        Select-Object -First 1

    if ($null -eq $voice) {
        throw "No enabled offline speech voice is installed for culture $Culture."
    }

    $synth.SelectVoice($voice.VoiceInfo.Name)
    $synth.Rate = -2
    $synth.Volume = 100
    $synth.Speak($Text)
}
finally {
    if ($null -ne $synth) {
        $synth.Dispose()
    }
}
