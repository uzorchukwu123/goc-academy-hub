const $ = id => document.getElementById(id);
let selected = null;
function setFile(file) { selected = file; $('fileRow').hidden = !file; $('fileName').textContent = file?.name || ''; $('fileSize').textContent = file ? `${(file.size / 1024 / 1024).toFixed(2)} MB` : ''; $('extract').disabled = !file; $('status').textContent = file ? 'Ready to extract' : 'Waiting for a document'; }
$('file').addEventListener('change', e => setFile(e.target.files[0]));
$('remove').addEventListener('click', () => { $('file').value = ''; setFile(null); });
const zone = $('dropzone');
for (const event of ['dragenter', 'dragover']) zone.addEventListener(event, e => {e.preventDefault(); zone.classList.add('drag');});
for (const event of ['dragleave', 'drop']) zone.addEventListener(event, e => {e.preventDefault(); zone.classList.remove('drag');});
zone.addEventListener('drop', e => setFile(e.dataTransfer.files[0]));
$('extract').addEventListener('click', async () => {
  if (!selected) return;
  const file = selected; $('extract').disabled = true; $('status').textContent = 'Extracting text…';
  $('copy').disabled = true; $('download').disabled = true;
  try {
    const form = new FormData(); form.append('file', file);
    const response = await fetch('/api/extract', {method:'POST', body:form});
    const data = await response.json(); if (!response.ok) throw new Error(data.error || 'Extraction failed.');
    $('result').value = data.text; $('empty').hidden = true; $('result').hidden = false;
    $('resultCount').textContent = `${data.page_count} ${data.page_count === 1 ? 'PAGE' : 'PAGES'}`;
    $('status').textContent = data.text.trim() ? 'Extraction complete' : 'No text found. Try a clearer scan.';
    $('copy').disabled = !data.text; $('download').disabled = !data.text;
    $('download').dataset.name = file.name.replace(/\.[^.]+$/, '') + '.txt';
  } catch (error) { $('status').textContent = error.message || 'Extraction failed.'; }
  finally { $('extract').disabled = !selected; }
});
$('copy').addEventListener('click', async () => { try { await navigator.clipboard.writeText($('result').value); $('status').textContent = 'Copied to clipboard'; } catch { $('status').textContent = 'Could not copy. Select the text to copy it.'; } });
$('download').addEventListener('click', () => { const url = URL.createObjectURL(new Blob([$('result').value], {type:'text/plain;charset=utf-8'})); const link = document.createElement('a'); link.href = url; link.download = $('download').dataset.name || 'extracted.txt'; link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000); });
