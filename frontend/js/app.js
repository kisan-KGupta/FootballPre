const API_BASE = '/api/v1';

// DOM Elements
const els = {
    navLinks: document.querySelectorAll('.nav-link'),
    sections: document.querySelectorAll('.section'),
    leagueTabs: document.getElementById('league-tabs'),
    standingsTabs: document.getElementById('standings-league-tabs'),
    matchesGrid: document.getElementById('matches-grid'),
    standingsWrapper: document.getElementById('standings-table-wrapper'),
    homeSelect: document.getElementById('home-team-select'),
    awaySelect: document.getElementById('away-team-select'),
    leagueSelect: document.getElementById('league-filter-select'),
    predictBtn: document.getElementById('predict-btn'),
    predResult: document.getElementById('prediction-result'),
    
    // Calendar
    calendarDateSelect: document.getElementById('calendar-date-select'),
    calendarMatchesGrid: document.getElementById('calendar-matches-grid'),
    
    // Stats
    statMatches: document.getElementById('stat-matches'),
    statTeams: document.getElementById('stat-teams'),
    statLeagues: document.getElementById('stat-leagues'),
};

// State
let leagues = [];
let allTeams = [];
let currentMatchesLeague = '';
let currentStandingsLeague = '';

// ── INIT ──
async function init() {
    setupNavigation();
    
    try {
        await Promise.all([
            fetchLeagues(),
            fetchTeams()
        ]);
        
        if (leagues.length > 0) {
            currentMatchesLeague = leagues[0].code;
            currentStandingsLeague = leagues[0].code;
            
            renderLeagueTabs(els.leagueTabs, currentMatchesLeague, (code) => {
                currentMatchesLeague = code;
                loadMatches(code);
            });
            
            renderLeagueTabs(els.standingsTabs, currentStandingsLeague, (code) => {
                currentStandingsLeague = code;
                loadStandings(code);
            });
            
            loadMatches(currentMatchesLeague);
            loadStandings(currentStandingsLeague);
            updateHeroStats();
            setupPredictor();
            setupCalendar();
        }
    } catch (e) {
        console.error("Initialization failed:", e);
    }
}

// ── NAVIGATION ──
function setupNavigation() {
    els.navLinks.forEach(link => {
        link.addEventListener('click', (e) => {
            e.preventDefault();
            const targetId = link.getAttribute('data-section');
            
            els.navLinks.forEach(l => l.classList.remove('active'));
            link.classList.add('active');
            
            els.sections.forEach(s => s.classList.add('hidden'));
            document.getElementById(targetId).classList.remove('hidden');
        });
    });
}

// ── DATA FETCHING ──
async function fetchLeagues() {
    const res = await fetch(`${API_BASE}/leagues`);
    leagues = await res.json();
}

async function fetchTeams() {
    const res = await fetch(`${API_BASE}/teams`);
    allTeams = await res.json();
}

function updateHeroStats() {
    const totalMatches = leagues.reduce((sum, l) => sum + l.match_count, 0);
    els.statMatches.textContent = totalMatches.toLocaleString() + '+';
    els.statTeams.textContent = allTeams.length.toString();
    els.statLeagues.textContent = leagues.length.toString();
}

// ── UI COMPONENTS ──
function renderLeagueTabs(container, activeCode, onClick) {
    container.innerHTML = '';
    leagues.forEach(league => {
        const btn = document.createElement('button');
        btn.className = `league-tab ${league.code === activeCode ? 'active' : ''}`;
        btn.textContent = league.name;
        btn.addEventListener('click', () => {
            container.querySelectorAll('.league-tab').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            onClick(league.code);
        });
        container.appendChild(btn);
    });
}

// ── MATCHES ──
async function loadMatches(leagueCode) {
    els.matchesGrid.innerHTML = '<div class="loading-spinner"><div class="spinner"></div><p>Loading matches...</p></div>';
    try {
        const res = await fetch(`${API_BASE}/matches/${leagueCode}?limit=12`);
        const matches = await res.json();
        
        if (matches.length === 0) {
            els.matchesGrid.innerHTML = '<p>No matches found.</p>';
            return;
        }
        
        els.matchesGrid.innerHTML = '';
        matches.forEach(m => {
            const date = new Date(m.date).toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
            
            let outcomeHtml = '';
            if (m.match_outcome) {
                let cls = '';
                let text = '';
                if (m.match_outcome === 'Home Win') { cls = 'outcome-home'; text = m.home_team + ' Win'; }
                else if (m.match_outcome === 'Away Win') { cls = 'outcome-away'; text = m.away_team + ' Win'; }
                else { cls = 'outcome-draw'; text = 'Draw'; }
                outcomeHtml = `<div class="match-outcome-badge ${cls}">${text}</div>`;
            }

            const html = `
                <div class="match-card">
                    <div class="match-card-header">
                        <span class="match-meta">${date}</span>
                        <span class="match-matchday">MD ${m.matchday}</span>
                    </div>
                    <div class="match-teams">
                        <div class="match-team">
                            <div class="match-team-name">${m.home_team}</div>
                        </div>
                        <div class="match-score">
                            <span>${m.home_score !== null ? m.home_score : '-'}</span>
                            <span class="match-score-separator">:</span>
                            <span>${m.away_score !== null ? m.away_score : '-'}</span>
                        </div>
                        <div class="match-team">
                            <div class="match-team-name">${m.away_team}</div>
                        </div>
                    </div>
                    <div style="text-align: center;">${outcomeHtml}</div>
                </div>
            `;
            els.matchesGrid.insertAdjacentHTML('beforeend', html);
        });
    } catch (e) {
        els.matchesGrid.innerHTML = '<p style="color:var(--accent-red)">Failed to load matches.</p>';
    }
}

// ── STANDINGS ──
async function loadStandings(leagueCode) {
    els.standingsWrapper.innerHTML = '<div class="loading-spinner"><div class="spinner"></div><p>Loading standings...</p></div>';
    try {
        const res = await fetch(`${API_BASE}/standings/${leagueCode}`);
        const standings = await res.json();
        
        if (!standings || standings.length === 0) {
            els.standingsWrapper.innerHTML = '<p>No standings available.</p>';
            return;
        }
        
        let html = `
            <table class="standings-table">
                <thead>
                    <tr>
                        <th class="center" style="width:50px">#</th>
                        <th>Team</th>
                        <th class="center" title="Played">P</th>
                        <th class="center" title="Won">W</th>
                        <th class="center" title="Drawn">D</th>
                        <th class="center" title="Lost">L</th>
                        <th class="center" title="Goal Difference">GD</th>
                        <th class="center" title="Points">Pts</th>
                        <th>Form</th>
                    </tr>
                </thead>
                <tbody>
        `;
        
        standings.forEach(row => {
            let posClass = 'pos-default';
            if (row.position === 1) posClass = 'pos-1';
            else if (row.position === 2) posClass = 'pos-2';
            else if (row.position === 3) posClass = 'pos-3';
            else if (row.position <= 4) posClass = 'pos-ucl';
            else if (row.position <= 6) posClass = 'pos-uel';
            else if (row.position >= standings.length - 2) posClass = 'pos-rel';
            
            const gdClass = row.gd > 0 ? 'gd-positive' : row.gd < 0 ? 'gd-negative' : '';
            const gdText = row.gd > 0 ? `+${row.gd}` : row.gd;
            
            const formHtml = `<div class="form-badges">` + 
                row.form.map(r => `<div class="form-badge form-${r}">${r}</div>`).join('') + 
                `</div>`;
            
            html += `
                <tr>
                    <td class="center"><div class="pos-badge ${posClass}">${row.position}</div></td>
                    <td class="team-name-cell">${row.name}</td>
                    <td class="center">${row.played}</td>
                    <td class="center">${row.won}</td>
                    <td class="center">${row.drawn}</td>
                    <td class="center">${row.lost}</td>
                    <td class="center gd-cell ${gdClass}">${gdText}</td>
                    <td class="center pts-cell">${row.points}</td>
                    <td>${formHtml}</td>
                </tr>
            `;
        });
        
        html += `</tbody></table>`;
        els.standingsWrapper.innerHTML = html;
        
    } catch (e) {
        els.standingsWrapper.innerHTML = '<p style="color:var(--accent-red)">Failed to load standings.</p>';
    }
}

// ── PREDICTOR ──
function setupPredictor() {
    // Populate leagues
    els.leagueSelect.innerHTML = '<option value="">All Leagues</option>';
    leagues.forEach(l => {
        els.leagueSelect.innerHTML += `<option value="${l.code}">${l.name}</option>`;
    });
    
    // Populate teams
    populateTeamsSelect();
    
    // Events
    els.leagueSelect.addEventListener('change', async (e) => {
        const code = e.target.value;
        if (!code) {
            populateTeamsSelect();
            return;
        }
        const res = await fetch(`${API_BASE}/teams?league_code=${code}`);
        const filteredTeams = await res.json();
        populateTeamsSelect(filteredTeams);
    });
    
    const checkSelections = () => {
        els.predictBtn.disabled = !els.homeSelect.value || !els.awaySelect.value || (els.homeSelect.value === els.awaySelect.value);
    };
    
    els.homeSelect.addEventListener('change', checkSelections);
    els.awaySelect.addEventListener('change', checkSelections);
    
    els.predictBtn.addEventListener('click', generatePrediction);
}

function populateTeamsSelect(teamsToUse = allTeams) {
    const t = [...teamsToUse].sort((a, b) => a.name.localeCompare(b.name));
    
    let html = '<option value="">Select team</option>';
    t.forEach(team => {
        html += `<option value="${team.id}">${team.name}</option>`;
    });
    
    els.homeSelect.innerHTML = html;
    els.awaySelect.innerHTML = html;
    els.predictBtn.disabled = true;
}

async function generatePrediction() {
    const homeId = els.homeSelect.value;
    const awayId = els.awaySelect.value;
    
    if (!homeId || !awayId) return;
    
    els.predictBtn.innerHTML = '<div class="spinner" style="width:20px;height:20px;border-width:2px;margin:0"></div> Generating...';
    els.predictBtn.disabled = true;
    els.predResult.classList.add('hidden');
    
    try {
        const res = await fetch(`${API_BASE}/predict/${homeId}/${awayId}`);
        const data = await res.json();
        renderPrediction(data);
    } catch (e) {
        els.predResult.innerHTML = '<p style="color:var(--accent-red)">Failed to generate prediction.</p>';
        els.predResult.classList.remove('hidden');
    } finally {
        els.predictBtn.innerHTML = '<span class="material-icons-outlined">auto_awesome</span> Generate Prediction';
        els.predictBtn.disabled = false;
    }
}

function renderPrediction(data) {
    const p = data.prediction;
    
    const maxOutcome = Math.max(p.prob_home, p.prob_draw, p.prob_away);
    const homeW = (p.prob_home * 100).toFixed(1);
    const drawW = (p.prob_draw * 100).toFixed(1);
    const awayW = (p.prob_away * 100).toFixed(1);
    
    const overW = p.prob_over_25 ? (p.prob_over_25 * 100).toFixed(1) : '50.0';
    const underW = p.prob_under_25 ? (p.prob_under_25 * 100).toFixed(1) : '50.0';
    
    const yesW = p.prob_btts_yes ? (p.prob_btts_yes * 100).toFixed(1) : '50.0';
    const noW = p.prob_btts_no ? (p.prob_btts_no * 100).toFixed(1) : '50.0';
    
    let riskCls = 'risk-medium';
    if (p.risk_level === 'low') riskCls = 'risk-low';
    if (p.risk_level === 'high') riskCls = 'risk-high';

    const h2hStr = `${data.h2h.home_wins}W - ${data.h2h.draws}D - ${data.h2h.away_wins}L`;
    
    const html = `
        <div class="pred-header">
            <div class="pred-teams-title">
                ${data.home_team.name} <span class="pred-vs">VS</span> ${data.away_team.name}
            </div>
            <div class="match-outcome-badge ${p.predicted_outcome === 'home' ? 'outcome-home' : p.predicted_outcome === 'away' ? 'outcome-away' : 'outcome-draw'}" style="font-size:14px; padding:6px 16px;">
                Prediction: ${p.predicted_outcome.toUpperCase()}
            </div>
        </div>
        
        <div class="prob-section">
            <div class="prob-section-title">Match Winner</div>
            <div class="prob-bar-group">
                <div class="prob-bar-row">
                    <div class="prob-label">Home</div>
                    <div class="prob-bar-track"><div class="prob-bar-fill home-bar" style="width: ${homeW}%">${homeW}%</div></div>
                </div>
                <div class="prob-bar-row">
                    <div class="prob-label">Draw</div>
                    <div class="prob-bar-track"><div class="prob-bar-fill draw-bar" style="width: ${drawW}%">${drawW}%</div></div>
                </div>
                <div class="prob-bar-row">
                    <div class="prob-label">Away</div>
                    <div class="prob-bar-track"><div class="prob-bar-fill away-bar" style="width: ${awayW}%">${awayW}%</div></div>
                </div>
            </div>
        </div>
        
        <div style="display:grid; grid-template-columns:1fr 1fr; gap:20px;">
            <div class="prob-section">
                <div class="prob-section-title">Goals (O/U 2.5)</div>
                <div class="prob-bar-group">
                    <div class="prob-bar-row">
                        <div class="prob-label">Over</div>
                        <div class="prob-bar-track"><div class="prob-bar-fill over-bar" style="width: ${overW}%">${overW}%</div></div>
                    </div>
                    <div class="prob-bar-row">
                        <div class="prob-label">Under</div>
                        <div class="prob-bar-track"><div class="prob-bar-fill under-bar" style="width: ${underW}%">${underW}%</div></div>
                    </div>
                </div>
            </div>
            
            <div class="prob-section">
                <div class="prob-section-title">Both Teams To Score</div>
                <div class="prob-bar-group">
                    <div class="prob-bar-row">
                        <div class="prob-label">Yes</div>
                        <div class="prob-bar-track"><div class="prob-bar-fill yes-bar" style="width: ${yesW}%">${yesW}%</div></div>
                    </div>
                    <div class="prob-bar-row">
                        <div class="prob-label">No</div>
                        <div class="prob-bar-track"><div class="prob-bar-fill no-bar" style="width: ${noW}%">${noW}%</div></div>
                    </div>
                </div>
            </div>
        </div>
        
        <div class="pred-confidence">
            <div class="confidence-value">${Math.round(p.confidence_score)}<span style="font-size:1.5rem;color:var(--text-muted)">/100</span></div>
            <div class="confidence-label">AI Confidence Score</div>
            <div class="risk-badge ${riskCls}">${p.risk_level} Risk</div>
        </div>
        
        <div class="stats-compare">
            <div class="stat-card">
                <div class="stat-card-title">${data.home_team.name} Recent Goals</div>
                <div class="stat-card-value">${data.home_stats.goals_scored_avg_5.toFixed(2)} <span style="font-size:0.9rem;color:var(--text-muted);font-weight:400">per game</span></div>
            </div>
            <div class="stat-card">
                <div class="stat-card-title">${data.away_team.name} Recent Goals</div>
                <div class="stat-card-value">${data.away_stats.goals_scored_avg_5.toFixed(2)} <span style="font-size:0.9rem;color:var(--text-muted);font-weight:400">per game</span></div>
            </div>
        </div>
    `;
    
    els.predResult.innerHTML = html;
    els.predResult.classList.remove('hidden');
}

// ── CALENDAR ──
async function setupCalendar() {
    try {
        const res = await fetch(`${API_BASE}/calendar/dates`);
        const dates = await res.json();
        
        let html = '<option value="">Select a date</option>';
        dates.forEach(d => {
            const displayDate = new Date(d).toLocaleDateString(undefined, { weekday: 'short', year: 'numeric', month: 'long', day: 'numeric' });
            html += `<option value="${d}">${displayDate}</option>`;
        });
        els.calendarDateSelect.innerHTML = html;
        
        els.calendarDateSelect.addEventListener('change', (e) => {
            const date = e.target.value;
            if (date) {
                loadCalendarMatches(date);
            } else {
                els.calendarMatchesGrid.innerHTML = '';
            }
        });
        
    } catch (e) {
        els.calendarDateSelect.innerHTML = '<option value="">Failed to load dates</option>';
    }
}

async function loadCalendarMatches(date) {
    els.calendarMatchesGrid.innerHTML = '<div class="loading-spinner"><div class="spinner"></div><p>Generating AI predictions...</p></div>';
    
    try {
        const res = await fetch(`${API_BASE}/calendar/matches/${date}`);
        const matches = await res.json();
        
        if (matches.length === 0) {
            els.calendarMatchesGrid.innerHTML = '<p>No matches scheduled for this date.</p>';
            return;
        }
        
        let html = '';
        matches.forEach(m => {
            let predHtml = '';
            if (m.prediction) {
                const p = m.prediction;
                const homeW = (p.prob_home * 100).toFixed(0);
                const drawW = (p.prob_draw * 100).toFixed(0);
                const awayW = (p.prob_away * 100).toFixed(0);
                
                let outcomeClass = 'outcome-draw';
                if (p.predicted_outcome === 'home') outcomeClass = 'outcome-home';
                if (p.predicted_outcome === 'away') outcomeClass = 'outcome-away';
                
                predHtml = `
                    <div style="margin-top: 16px; padding-top: 16px; border-top: 1px solid var(--border-subtle)">
                        <div class="match-meta" style="margin-bottom: 8px;">AI Prediction</div>
                        <div class="match-outcome-badge ${outcomeClass}" style="margin-top: 0; margin-bottom: 12px; display: block; text-align: center;">
                            ${p.predicted_outcome.toUpperCase()} WIN
                        </div>
                        <div style="display:flex; justify-content:space-between; font-size:11px; font-weight:600; color:var(--text-secondary)">
                            <span style="color:var(--accent-green)">H: ${homeW}%</span>
                            <span style="color:var(--accent-amber)">D: ${drawW}%</span>
                            <span style="color:var(--accent-blue)">A: ${awayW}%</span>
                        </div>
                        <div style="display:flex; height:6px; border-radius:3px; overflow:hidden; margin-top:4px;">
                            <div style="background:var(--accent-green); width:${homeW}%"></div>
                            <div style="background:var(--accent-amber); width:${drawW}%"></div>
                            <div style="background:var(--accent-blue); width:${awayW}%"></div>
                        </div>
                    </div>
                `;
            } else {
                predHtml = `<div style="margin-top: 16px; font-size: 12px; color:var(--text-muted)">Prediction unavailable</div>`;
            }

            html += `
                <div class="match-card">
                    <div class="match-card-header">
                        <span class="match-meta">${m.competition}</span>
                    </div>
                    <div class="match-teams" style="margin-bottom: 8px;">
                        <div class="match-team">
                            <div class="match-team-name">${m.home_team}</div>
                        </div>
                        <div class="match-score" style="font-size: 1.2rem;">
                            <span class="match-score-separator">vs</span>
                        </div>
                        <div class="match-team">
                            <div class="match-team-name">${m.away_team}</div>
                        </div>
                    </div>
                    ${predHtml}
                </div>
            `;
        });
        
        els.calendarMatchesGrid.innerHTML = html;
        
    } catch (e) {
        els.calendarMatchesGrid.innerHTML = '<p style="color:var(--accent-red)">Failed to load predictions.</p>';
    }
}

// Start
document.addEventListener('DOMContentLoaded', init);
