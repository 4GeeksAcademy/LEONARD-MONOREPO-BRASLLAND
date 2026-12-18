var l=document.getElementById("reporting-period"),c=document.getElementById("reporting-status"),d=document.getElementById("reporting-error"),u=document.getElementById("reporting-content");function g(t){let e=new Date(`${t}T00:00:00Z`);return Number.isNaN(e.getTime())?"This week":`Week of Monday ${new Intl.DateTimeFormat("en-GB",{day:"numeric",month:"long",year:"numeric",timeZone:"UTC"}).format(e)}`}function a(t,e){let n=Number(t);return`${e==="COP"?"COP":"USD"} ${Number.isFinite(n)?n.toLocaleString("en-US",{maximumFractionDigits:2}):"0"}`}function m(t,e){let n=document.getElementById(t==="COP"?"cop-location-table":"usd-location-table"),s=document.getElementById(t==="COP"?"cop-kpi-summary":"usd-kpi-summary"),r=e.map(o=>`
    <tr>
      <td>${o.location_id}</td>
      <td>${a(o.total_purchase_cost,t)}</td>
      <td>${a(o.total_waste_cost,t)}</td>
      <td>${(Number(o.waste_ratio)*100).toFixed(2)}%</td>
      <td>${o.stockout_events_count}</td>
      <td>${o.price_alert_events_count}</td>
    </tr>
  `).join("");e.length===0?n.innerHTML=`<p>No ${t} locations are available for this reporting week.</p>`:n.innerHTML=`
    <table>
      <thead><tr>
        <th>Location</th><th>Purchase Cost per Location</th><th>Waste Cost per Location</th>
        <th>Waste Ratio</th><th>Stockout Frequency</th><th>Price Alert Frequency</th>
      </tr></thead>
      <tbody>${r}</tbody>
    </table>
  `;let p=e.reduce((o,i)=>o+Number(i.total_purchase_cost),0),h=e.reduce((o,i)=>o+Number(i.total_waste_cost),0);s.innerHTML=`
    <p><strong>Purchase Cost per Location:</strong> ${a(p,t)} across ${e.length} locations</p>
    <p><strong>Waste Cost per Location:</strong> ${a(h,t)} across ${e.length} locations</p>
  `}async function y(){c.textContent="Loading weekly reporting data...",d.hidden=!0,u.hidden=!0;try{let t=await fetch("/api/backend/reporting/weekly-location-performance",{cache:"no-store"});if(!t.ok)throw new Error("The weekly report is temporarily unavailable. Please try again shortly.");let e=await t.json();l.textContent=g(e.week_start),c.textContent="Weekly report loaded.";let n=e.locations.filter(r=>r.currency==="COP"),s=e.locations.filter(r=>r.currency==="USD");m("COP",n),m("USD",s),u.hidden=!1}catch(t){l.textContent="Weekly report unavailable",c.textContent="",d.textContent=t instanceof Error?t.message:"The weekly report is temporarily unavailable. Please try again shortly.",d.hidden=!1}}y();
