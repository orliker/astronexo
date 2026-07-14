const fs = require('fs');
const path = require('path');

const AQUI = __dirname;
const colaPath = path.join(AQUI, 'cola_leads.json');
const leadsPath = path.join(AQUI, 'leads.json');

const data = JSON.parse(fs.readFileSync(colaPath, 'utf8'));
const allLeads = data.leads || [];

// Filter: no website, has email, restaurant, Portuguese
const noWebEmail = allLeads.filter(l =>
  l.tiene_web === false &&
  l.tiene_email === true &&
  l.email && l.email.includes('@') &&
  l.nicho === 'restaurante'
);

// Dedupe by email
const seen = new Set();
const unique = noWebEmail.filter(l => {
  const e = l.email.toLowerCase();
  if (seen.has(e)) return false;
  seen.add(e);
  return true;
});

// Filter Portuguese
const ptCities = ['Lisboa','Porto','Braga','Coimbra','Aveiro','Cascais','Funchal','Almada','Leiria','Ponta Delgada','Evora','Setubal','Faro','Beja','Castelo Branco','Guarda','Viseu','Vila Real','Braganca','Santarem','Portalegre','Lagos','Portimao','Albufeira','Sintra','Oeiras','Vila Nova de Gaia','Guimaraes'];
const portuguese = unique.filter(l => {
  if (l.telefono && l.telefono.startsWith('351')) return true;
  return ptCities.some(c => l.ciudad && l.ciudad.toLowerCase().includes(c.toLowerCase()));
});

console.log('Portuguese restaurant leads to inject:', portuguese.length);

// Build personalized email content for each lead
const enriched = portuguese.map(l => {
  const nombre = l.nombre || 'estabelecimento';
  const ciudad = l.ciudad || 'Portugal';
  const email = l.email;

  const asunto = `Website para ${nombre} - menu digital em 2 horas`;

  const cuerpo = `Olá ${nombre},

O meu nome é Alex e trabalho com restaurantes em ${ciudad} que ainda não têm presença online.

Notei que ${nombre} não tem website. Hoje em dia, muitos clientes procuram o menu online antes de visitar um restaurante - sem website, perdem-se clientes todos os dias.

Ofereço um serviço rápido e acessível:

✅ Website com menu digital (QR code para a mesa)
✅ Página otimizada para telemóvel
✅ Funciona com Google Maps e reservas
✅ Entrega em 2 horas
✅ Apenas 79€ (pagamento por MB Way)

Sem mensalidades. Sem contratos. O site é seu.

Se tiver interesse, responda a este email ou contacte-me por WhatsApp: +351 938 449 193

Com os melhores cumprimentos,
Alex - AstroNexo Studio

(Se preferir não receber mais mensagens, responda com 'remover'.)`;

  return {
    ...l,
    canal: 'email',
    canal_pref: 'email',
    oferta: 'Website + Menu QR Digital',
    oferta_precio: '79€',
    personalizado: true,
    email_asunto: asunto,
    email_cuerpo: cuerpo,
    mensaje: `Olá ${nombre}, notei que não têm website. Ofereço website com menu digital QR por 79€, entrega em 2h. Interessados?`,
    seguimiento: `Olá, apenas para retomar contacto. Se faz sentido ter uma presença online para ${nombre}, diga-me. Sem compromisso.`
  };
});

// Load existing leads.json
const existingLeads = JSON.parse(fs.readFileSync(leadsPath, 'utf8'));
const existingEmails = new Set(existingLeads.filter(l => l.email).map(l => l.email.toLowerCase()));

// Only add new ones not already in leads.json
const newLeads = enriched.filter(l => !existingEmails.has(l.email.toLowerCase()));
console.log('New leads to add to leads.json:', newLeads.length);

// Merge and save
const merged = [...existingLeads, ...newLeads];
fs.writeFileSync(leadsPath, JSON.stringify(merged, null, 2), 'utf8');
console.log('leads.json updated. Total leads now:', merged.length);
console.log('New Portuguese restaurant email leads ready for outreach.');
