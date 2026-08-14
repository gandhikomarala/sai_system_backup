$lines = Get-Content 'server.js'
$lines[1332] = '    res.json({ nextCode, prefix, users: users.rows, rolePrefixes: ROLE_CODE_PREFIX });'
Set-Content 'server.js' $lines
Write-Host "Fixed line 1333 successfully"
