$json = Get-Content "test_timetable.json" -Raw
$response = Invoke-RestMethod -Uri "http://localhost:5000/api/generate-timetable" -Method POST -Body $json -ContentType "application/json"
$response | ConvertTo-Json -Depth 10
