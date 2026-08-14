// offer_letter.js
document.getElementById('offerForm').addEventListener('submit', async (e) => {
  e.preventDefault();
  const form = e.target;
  const data = {
    employee_id: Number(form.employee_id.value),
    position: form.position.value,
    salary: Number(form.salary.value),
    join_date: form.join_date.value,
    content: ''
  };
  try {
    // Create the offer entry first
    const createRes = await fetch('/api/offers', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data)
    });
    if (!createRes.ok) throw new Error('Failed to create offer');
    const offer = await createRes.json();
    // Generate PDF for the created offer
    const genRes = await fetch(`/api/offers/${offer.id}/generate`, {
      method: 'POST'
    });
    if (!genRes.ok) throw new Error('Failed to generate PDF');
    const { fileUrl } = await genRes.json();
    // Trigger download
    const link = document.createElement('a');
    link.href = fileUrl;
    link.download = `offer_${offer.id}.pdf`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    document.getElementById('result').innerHTML = `<p class="success">Offer PDF generated and downloaded.</p>`;
  } catch (err) {
    console.error(err);
    document.getElementById('result').innerHTML = `<p class="error">${err.message}</p>`;
  }
});
