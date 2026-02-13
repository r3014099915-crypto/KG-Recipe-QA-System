function submitQuestion() {
  const question = document.getElementById('question').value;

  fetch('/api/qa', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ q: question })
  })
  .then(response => response.json())
  .then(data => {
    const responseDiv = document.getElementById('response');
    responseDiv.style.display = 'block';
    responseDiv.innerHTML = `<pre>${JSON.stringify(data, null, 2)}</pre>`;
  })
  .catch(() => {
    const responseDiv = document.getElementById('response');
    responseDiv.style.display = 'block';
    responseDiv.innerHTML = "请求失败";
  });
}
