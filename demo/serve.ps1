# IDT Ontology Query Lab — local static server for Windows (no installs needed)
# Usage, from the repository root:
#   powershell -ExecutionPolicy Bypass -File .\demo\serve.ps1
# Then open http://localhost:8766/demo/  — stop with Ctrl+C.
# Any static web server works too, e.g. `python -m http.server 8766` from the repository root.
param([int]$Port = 8766)
$Root = Split-Path $PSScriptRoot -Parent
$types = @{ '.html'='text/html; charset=utf-8'; '.js'='text/javascript; charset=utf-8'; '.wasm'='application/wasm';
            '.ttl'='text/turtle; charset=utf-8'; '.md'='text/markdown; charset=utf-8' }
$listener = New-Object System.Net.HttpListener
$listener.Prefixes.Add("http://localhost:$Port/")
$listener.Start()
Write-Output "IDT Ontology Query Lab: http://localhost:$Port/demo/  (Ctrl+C to stop)"
try {
  while ($listener.IsListening) {
    $ctx = $listener.GetContext()
    try {
      $path = [Uri]::UnescapeDataString($ctx.Request.Url.AbsolutePath.TrimStart('/'))
      if ($path -eq '' ) { $ctx.Response.Redirect("/demo/"); continue }
      if ($path.EndsWith('/')) { $path += 'index.html' }
      $file = $null
      if ($path -notmatch '\.\.') { $file = Join-Path $Root $path }
      if ($file -and (Test-Path -LiteralPath $file -PathType Leaf)) {
        $bytes = [System.IO.File]::ReadAllBytes($file)
        $ext = [System.IO.Path]::GetExtension($file).ToLower()
        $ctx.Response.ContentType = $(if ($types.ContainsKey($ext)) { $types[$ext] } else { 'application/octet-stream' })
        $ctx.Response.ContentLength64 = $bytes.Length
        if ($ctx.Request.HttpMethod -ne 'HEAD') { $ctx.Response.OutputStream.Write($bytes, 0, $bytes.Length) }
      } else { $ctx.Response.StatusCode = 404 }
    } catch {
      Write-Output "Request failed: $($_.Exception.Message)"
    } finally {
      try { $ctx.Response.Close() } catch {}
    }
  }
} finally { $listener.Stop() }
