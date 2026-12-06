
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$Text,

    [ValidateSet("hi-IN", "en-US")]
    [string]$Culture = "hi-IN",

    [ValidateSet("calm", "deep", "normal")]
    [string]$VoiceStyle = "calm"
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($Text)) {
    throw "Speech text empty nahi ho sakta."
}

if ($Text.Length -gt 500) {
    throw "Speech text 500 characters se zyada nahi ho sakta."
}

$synth = $null

try {
    Add-Type -AssemblyName System.Speech

    $synth = New-Object System.Speech.Synthesis.SpeechSynthesizer

    # Preferred voices: exact names first.
    $preferredVoices = if ($Culture -eq "hi-IN") {
        @(
            "Microsoft Hemant",
            "Microsoft Kalpana",
            "Microsoft Ravi",
            "Microsoft Heera"
        )
    }
    else {
        @(
            "Microsoft David Desktop",
            "Microsoft Zira Desktop",
            "Microsoft Mark"
        )
    }

    $selectedVoice = $null
    $installedVoices = @($synth.GetInstalledVoices())

    foreach ($voiceName in $preferredVoices) {
        $match = $installedVoices |
            Where-Object {
                $_.Enabled -and
                $_.VoiceInfo.Name -eq $voiceName
            } |
            Select-Object -First 1

        if ($null -ne $match) {
            $selectedVoice = $match
            break
        }
    }

    # Fallback: find any enabled voice for the requested culture.
    if ($null -eq $selectedVoice) {
        $selectedVoice = $installedVoices |
            Where-Object {
                $_.Enabled -and
                $_.VoiceInfo.Culture.Name -eq $Culture
            } |
            Select-Object -First 1
    }

    
if ($null -eq $selectedVoice) {
    Write-Warning "Hindi voice unavailable. Using English fallback voice."

    $selectedVoice = $installedVoices |
        Where-Object {
            $_.Enabled -and
            $_.VoiceInfo.Culture.Name -eq "en-US"
        } |
        Select-Object -First 1
}

if ($null -eq $selectedVoice) {
    throw "No enabled compatible Windows speech voice is available."
}


    $synth.SelectVoice($selectedVoice.VoiceInfo.Name)

    # Keep speech controlled and slightly slow.
    switch ($VoiceStyle) {
        "calm" {
            $synth.Rate = -1
        }
        "deep" {
            $synth.Rate = -2
        }
        default {
            $synth.Rate = 0
        }
    }

    $synth.Volume = 100

    $synth.Speak($Text)
}
finally {
    if ($null -ne $synth) {
        $synth.Dispose()
    }
}
