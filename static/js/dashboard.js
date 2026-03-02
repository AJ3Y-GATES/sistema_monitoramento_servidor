function fetchMetrics() {
    fetch('/metrics/latest')
        .then(response => response.json())
        .then(data => {
            if(data.length > 0){
                const latest = data[0];
                document.getElementById('cpu').innerText = latest.cpu + ' %';
                document.getElementById('ram').innerText = latest.ram + ' %';
                document.getElementById('disco').innerText = latest.disco + ' %';
                document.getElementById('dhcp').innerText = latest.dhcp;
            }
        });
}

// Atualiza a cada 5 segundos
setInterval(fetchMetrics, 5000);
fetchMetrics();