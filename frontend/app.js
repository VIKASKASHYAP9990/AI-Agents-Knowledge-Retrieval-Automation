/**
 * AI Scholarship Finder - Frontend Controller (SPA)
 */

document.addEventListener('DOMContentLoaded', () => {
    // API Configuration
    const API_BASE = window.location.origin.startsWith('http') ? window.location.origin : 'http://127.0.0.1:8000';

    // Global App State
    const state = {
        activeView: 'dashboard-view',
        scholarships: [],
        analytics: null,
        charts: {
            category: null,
            education: null
        }
    };

    // Initialize the App
    init();

    function init() {
        setupNavigation();
        checkApiHealth();
        loadDashboardView(); // Load initial view
        setupFilters();
        setupIngestion();
        setupRecommendations();
        setupReminders();
        setupModal();
    }

    // --- 1. HEALTH CHECK & STATUS BAR ---
    async function checkApiHealth() {
        const indicator = document.querySelector('#api-status-badge .status-indicator');
        const text = document.querySelector('#api-status-badge .status-text');
        const headerBadgeText = document.getElementById('gemini-status-text');
        const headerBadge = document.querySelector('.gemini-status-indicator');

        try {
            const res = await fetch(`${API_BASE}/api/health`);
            const data = await res.json();
            
            if (data.status === 'healthy') {
                indicator.className = 'status-indicator green';
                text.textContent = 'API Connected';
                
                if (data.gemini_active) {
                    headerBadge.classList.add('active');
                    headerBadgeText.textContent = 'Gemini Active';
                    headerBadge.setAttribute('title', 'AI services are powered by Gemini.');
                } else {
                    headerBadge.classList.remove('active');
                    headerBadgeText.textContent = 'AI Fallback Mode';
                    headerBadge.setAttribute('title', 'API key missing. Running with mock/rule-based engine.');
                }
            } else {
                indicator.className = 'status-indicator yellow';
                text.textContent = 'API Warning';
            }
        } catch (err) {
            console.error('API connection failed:', err);
            indicator.className = 'status-indicator red';
            text.textContent = 'API Offline';
            showToast('Cannot connect to backend server. Make sure run.py is running.', 'error');
        }
    }

    // --- 2. SPA NAVIGATION ---
    function setupNavigation() {
        const navItems = document.querySelectorAll('.nav-item');
        const viewContainers = document.querySelectorAll('.view-container');

        navItems.forEach(item => {
            item.addEventListener('click', () => {
                const targetViewId = item.getAttribute('data-target');
                
                // Update navigation selection
                navItems.forEach(n => n.classList.remove('active'));
                item.classList.add('active');

                // Update visible view
                viewContainers.forEach(v => v.classList.remove('active'));
                const targetView = document.getElementById(targetViewId);
                targetView.classList.add('active');

                state.activeView = targetViewId;
                
                // Trigger view-specific data loads
                if (targetViewId === 'dashboard-view') {
                    loadDashboardView();
                } else if (targetViewId === 'browse-view') {
                    loadBrowseView();
                } else if (targetViewId === 'deadlines-view') {
                    loadDeadlinesView();
                }
            });
        });

        // Setup shortcuts on dashboard
        document.getElementById('go-to-deadlines-btn').addEventListener('click', () => {
            document.querySelector('[data-target="deadlines-view"]').click();
        });
        document.getElementById('dashboard-ingest-btn').addEventListener('click', () => {
            document.querySelector('[data-target="ingest-view"]').click();
        });
    }

    // --- 3. VIEW: DASHBOARD & ANALYTICS ---
    async function loadDashboardView() {
        const totalCountVal = document.getElementById('stat-total-count');
        const totalFundingVal = document.getElementById('stat-total-funding');
        const avgFundingVal = document.getElementById('stat-avg-funding');
        const deadlineListContainer = document.getElementById('dashboard-deadlines-list');

        try {
            const res = await fetch(`${API_BASE}/api/analytics`);
            const data = await res.json();
            state.analytics = data;

            // 1. Update KPI numbers
            totalCountVal.textContent = data.total_count.toLocaleString();
            totalFundingVal.textContent = formatCurrency(data.total_funding);
            avgFundingVal.textContent = formatCurrency(data.average_amount);

            // 2. Render Charts
            renderCategoryChart(data.category_distribution);
            renderEducationChart(data.education_distribution);

            // 3. Render Upcoming Deadlines List
            deadlineListContainer.innerHTML = '';
            if (data.upcoming_deadlines && data.upcoming_deadlines.length > 0) {
                data.upcoming_deadlines.forEach(item => {
                    const daysClass = item.days_remaining <= 30 ? 'red' : (item.days_remaining <= 60 ? 'yellow' : 'green');
                    const formattedDate = formatDateString(item.deadline);

                    const div = document.createElement('div');
                    div.className = 'dashboard-deadline-card';
                    div.innerHTML = `
                        <span class="dd-title">${item.title}</span>
                        <div style="display: flex; align-items: center; gap: 12px;">
                            <span style="color: var(--text-muted); font-size: 11px;">${formattedDate}</span>
                            <span class="dd-days ${daysClass}">${item.days_remaining} days left</span>
                        </div>
                    `;
                    div.style.cursor = 'pointer';
                    div.addEventListener('click', () => openScholarshipDetails(item.id));
                    deadlineListContainer.appendChild(div);
                });
            } else {
                deadlineListContainer.innerHTML = `<div class="empty-state-small" style="text-align: center; color: var(--text-muted); font-size: 13px; padding: 20px;">No upcoming deadlines found.</div>`;
            }

        } catch (err) {
            console.error('Error loading analytics:', err);
            showToast('Failed to load dashboard statistics.', 'error');
        }
    }

    // --- CHART DRAWING FUNCTIONS ---
    function renderCategoryChart(distribution) {
        const ctx = document.getElementById('categoryChart').getContext('2d');
        
        // Destroy existing chart if it exists
        if (state.charts.category) {
            state.charts.category.destroy();
        }

        const labels = distribution.map(d => d.category);
        const dataValues = distribution.map(d => d.total_funding);
        const counts = distribution.map(d => d.count);

        state.charts.category = new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: labels,
                datasets: [{
                    data: dataValues,
                    backgroundColor: [
                        '#6366f1', // Indigo
                        '#10b981', // Emerald
                        '#0ea5e9', // Sky Blue
                        '#a855f7'  // Purple
                    ],
                    borderColor: '#121826',
                    borderWidth: 2,
                    hoverOffset: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: {
                            color: '#94a3b8',
                            font: { family: 'Inter', size: 12 }
                        }
                    },
                    tooltip: {
                        callbacks: {
                            label: function(context) {
                                const idx = context.dataIndex;
                                const val = formatCurrency(context.parsed);
                                return ` Funding: ${val} (${counts[idx]} awards)`;
                            }
                        }
                    }
                }
            }
        });
    }

    function renderEducationChart(distribution) {
        const ctx = document.getElementById('educationChart').getContext('2d');
        
        // Destroy existing chart if it exists
        if (state.charts.education) {
            state.charts.education.destroy();
        }

        const labels = distribution.map(d => d.level);
        const counts = distribution.map(d => d.count);

        state.charts.education = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Number of Scholarships',
                    data: counts,
                    backgroundColor: 'rgba(99, 102, 241, 0.4)',
                    borderColor: '#6366f1',
                    borderWidth: 2,
                    borderRadius: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    x: {
                        grid: { display: false },
                        ticks: { color: '#94a3b8', font: { family: 'Inter' } }
                    },
                    y: {
                        grid: { color: '#1f293d' },
                        ticks: { color: '#94a3b8', stepSize: 1 }
                    }
                }
            }
        });
    }

    // --- 4. VIEW: BROWSE SCHOLARSHIPS ---
    async function loadBrowseView() {
        const container = document.getElementById('scholarships-container');
        const resultsCountText = document.getElementById('results-count-text');
        
        container.innerHTML = '<div class="loading-spinner"></div>';

        // Gather query parameters
        const searchVal = document.getElementById('filter-search').value;
        const educationVal = document.getElementById('filter-education').value;
        const categoryVal = document.getElementById('filter-category').value;
        const locationVal = document.getElementById('filter-location').value;
        const amountVal = document.getElementById('filter-amount').value;
        const incomeVal = document.getElementById('filter-income').value;
        const sortBy = document.getElementById('results-sort').value;

        // Build URL
        const params = new URLSearchParams();
        if (searchVal) params.append('search', searchVal);
        if (educationVal) params.append('education_level', educationVal);
        if (categoryVal) params.append('category', categoryVal);
        if (locationVal) params.append('location', locationVal);
        if (amountVal) params.append('min_amount', amountVal);
        if (incomeVal) params.append('max_income', incomeVal);

        try {
            const res = await fetch(`${API_BASE}/api/scholarships?${params.toString()}`);
            let scholarships = await res.json();
            
            // Apply sorting in JavaScript
            sortScholarships(scholarships, sortBy);
            state.scholarships = scholarships;

            resultsCountText.textContent = `${scholarships.length} scholarship${scholarships.length === 1 ? '' : 's'} found`;
            container.innerHTML = '';

            if (scholarships.length === 0) {
                container.innerHTML = `
                    <div class="empty-state" style="grid-column: span 2; margin: 40px auto;">
                        <i class="fa-solid fa-graduation-cap empty-icon"></i>
                        <h4>No Scholarships Found</h4>
                        <p>We couldn't find any scholarships matching your search criteria. Try modifying your filter values or keyword searches.</p>
                    </div>`;
                return;
            }

            scholarships.forEach(s => {
                const card = createScholarshipCard(s);
                container.appendChild(card);
            });

        } catch (err) {
            console.error('Error fetching scholarships:', err);
            container.innerHTML = `<p style="grid-column: span 2; text-align: center; color: var(--color-danger)">Failed to load scholarships. Check server connection.</p>`;
        }
    }

    function sortScholarships(list, criteria) {
        if (criteria === 'deadline') {
            list.sort((a, b) => {
                if (!a.deadline) return 1;
                if (!b.deadline) return -1;
                return new Date(a.deadline) - new Date(b.deadline);
            });
        } else if (criteria === 'amount_desc') {
            list.sort((a, b) => b.amount_value - a.amount_value);
        } else if (criteria === 'amount_asc') {
            list.sort((a, b) => a.amount_value - b.amount_value);
        } else if (criteria === 'title') {
            list.sort((a, b) => a.title.localeCompare(b.title));
        }
    }

    function createScholarshipCard(s) {
        const div = document.createElement('div');
        div.className = 'scholarship-card';
        
        // Category class for badges
        const catClass = getCategoryBadgeClass(s.category);
        
        // Days remaining computation
        let deadlineMarkup = 'TBD';
        let nearClass = '';
        if (s.deadline) {
            const diffDays = Math.ceil((new Date(s.deadline) - new Date()) / (1000 * 60 * 60 * 24));
            if (diffDays >= 0) {
                deadlineMarkup = `Ends ${formatDateString(s.deadline)}`;
                if (diffDays <= 30) {
                    nearClass = 'near';
                    deadlineMarkup += ` (${diffDays}d left)`;
                }
            } else {
                deadlineMarkup = `Closed ${formatDateString(s.deadline)}`;
                nearClass = 'near';
            }
        }

        div.innerHTML = `
            <div>
                <div class="card-header-row">
                    <h4 class="card-title">${s.title}</h4>
                    <span class="card-amount-tag">${s.amount}</span>
                </div>
                <div class="card-provider">by ${s.provider}</div>
                <p class="card-desc">${s.description || 'No description provided.'}</p>
                <div class="card-meta-row">
                    <span class="badge ${catClass}">${s.category}</span>
                    <span class="badge-outline">${s.education_level}</span>
                    <span class="badge-outline"><i class="fa-solid fa-location-dot"></i> ${s.location}</span>
                    ${s.min_gpa ? `<span class="badge-outline">Min GPA: ${s.min_gpa}</span>` : ''}
                </div>
            </div>
            <div class="card-footer-row">
                <div class="deadline-indicator ${nearClass}">
                    <i class="fa-regular fa-clock"></i>
                    <span>${deadlineMarkup}</span>
                </div>
                <span class="card-action-hint">View Details <i class="fa-solid fa-chevron-right"></i></span>
            </div>
        `;

        div.addEventListener('click', () => openScholarshipDetails(s.id));
        return div;
    }

    function getCategoryBadgeClass(cat) {
        switch(cat.toLowerCase()) {
            case 'stem': return 'badge-stem';
            case 'need-based': return 'badge-need';
            case 'merit-based': return 'badge-merit';
            case 'minority': return 'badge-minority';
            default: return 'badge-outline';
        }
    }

    function setupFilters() {
        const filters = ['filter-education', 'filter-category', 'results-sort', 'filter-amount', 'filter-income'];
        
        filters.forEach(id => {
            document.getElementById(id).addEventListener('change', loadBrowseView);
        });

        // Add inputs debounce for text typing filters
        let debounceTimer;
        ['filter-search', 'filter-location'].forEach(id => {
            document.getElementById(id).addEventListener('input', () => {
                clearTimeout(debounceTimer);
                debounceTimer = setTimeout(loadBrowseView, 400); // 400ms delay
            });
        });

        // Global quick search in header
        document.getElementById('global-search').addEventListener('input', (e) => {
            const val = e.target.value;
            const browseTab = document.querySelector('[data-target="browse-view"]');
            
            // Redirect to browse view if not already there
            if (state.activeView !== 'browse-view') {
                browseTab.click();
            }
            
            document.getElementById('filter-search').value = val;
            loadBrowseView();
        });

        // Clear Filters button
        document.getElementById('btn-clear-filters').addEventListener('click', () => {
            document.getElementById('filter-search').value = '';
            document.getElementById('filter-education').value = '';
            document.getElementById('filter-category').value = '';
            document.getElementById('filter-location').value = '';
            document.getElementById('filter-amount').value = '';
            document.getElementById('filter-income').value = '';
            loadBrowseView();
        });
    }

    // --- 5. DETAILS MODAL ---
    function setupModal() {
        const modal = document.getElementById('details-modal');
        const closeBtn = document.getElementById('modal-close');

        closeBtn.addEventListener('click', () => {
            modal.classList.remove('active');
        });

        // Close on backdrop click
        modal.addEventListener('click', (e) => {
            if (e.target === modal) {
                modal.classList.remove('active');
            }
        });
    }

    async function openScholarshipDetails(id) {
        const modal = document.getElementById('details-modal');
        
        try {
            const res = await fetch(`${API_BASE}/api/scholarships/${id}`);
            if (res.status === 404) {
                showToast('Scholarship details could not be found.', 'error');
                return;
            }
            const s = await res.json();

            // Populate text
            document.getElementById('modal-title').textContent = s.title;
            document.getElementById('modal-amount').textContent = s.amount;
            document.getElementById('modal-deadline').textContent = s.deadline ? formatDateString(s.deadline) : 'TBD';
            document.getElementById('modal-location').textContent = s.location;
            
            const catBadge = document.getElementById('modal-category');
            catBadge.textContent = s.category;
            catBadge.className = `badge ${getCategoryBadgeClass(s.category)}`;
            
            document.getElementById('modal-level').textContent = s.education_level;
            document.getElementById('modal-provider').textContent = s.provider;
            
            document.getElementById('modal-desc').textContent = s.description || 'No description available.';
            document.getElementById('modal-eligibility').textContent = s.eligibility_criteria || 'No eligibility details provided.';
            document.getElementById('modal-steps').textContent = s.application_steps || 'No steps provided.';
            document.getElementById('modal-documents').textContent = s.required_documents || 'None listed.';
            
            // AI summary box
            const aiSec = document.getElementById('modal-ai-summary-sec');
            if (s.ai_summary) {
                aiSec.style.display = 'block';
                document.getElementById('modal-ai-summary').textContent = s.ai_summary;
            } else {
                aiSec.style.display = 'none';
            }

            // Apply Button Link
            const applyBtn = document.getElementById('modal-apply-btn');
            if (s.source_url) {
                applyBtn.setAttribute('href', s.source_url);
                applyBtn.style.display = 'inline-flex';
            } else {
                applyBtn.style.display = 'none';
            }

            // Show Modal
            modal.classList.add('active');

        } catch (err) {
            console.error('Error opening details:', err);
            showToast('Error loading details.', 'error');
        }
    }

    // --- 6. VIEW: AI MATCHMAKER ---
    function setupRecommendations() {
        const form = document.getElementById('profile-matcher-form');
        const resultsContainer = document.getElementById('recommendations-results-container');
        
        // Attempt to load profile from localStorage if it exists
        const cachedProfile = localStorage.getItem('scholarai_profile');
        if (cachedProfile) {
            try {
                const profile = JSON.parse(cachedProfile);
                document.getElementById('profile-name').value = profile.name || '';
                document.getElementById('profile-education').value = profile.education_level || 'Undergraduate';
                document.getElementById('profile-gpa').value = profile.gpa || '';
                document.getElementById('profile-major').value = profile.field_of_study || '';
                document.getElementById('profile-state').value = profile.state || '';
                document.getElementById('profile-income').value = profile.income || '';
                document.getElementById('profile-interests').value = profile.interests || '';
            } catch (e) {
                console.error("Local profile cache corrupt", e);
            }
        }

        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const submitBtn = document.getElementById('btn-submit-profile');
            const originalBtnHtml = submitBtn.innerHTML;
            
            // Show loading state
            submitBtn.disabled = true;
            submitBtn.innerHTML = `<div class="loading-spinner-small"></div> Evaluating matches...`;
            resultsContainer.innerHTML = `
                <div class="empty-state">
                    <div class="loading-spinner"></div>
                    <h4>AI Engine is Matching...</h4>
                    <p>Comparing your GPA, income constraints, and location criteria. Gemini is compiling personalized justifications and application tasks.</p>
                </div>`;

            // Prepare payload
            const profile = {
                name: document.getElementById('profile-name').value,
                education_level: document.getElementById('profile-education').value,
                gpa: parseFloat(document.getElementById('profile-gpa').value),
                field_of_study: document.getElementById('profile-major').value || null,
                state: document.getElementById('profile-state').value,
                income: document.getElementById('profile-income').value ? parseFloat(document.getElementById('profile-income').value) : null,
                interests: document.getElementById('profile-interests').value || null
            };

            // Save to localStorage for convenience
            localStorage.setItem('scholarai_profile', JSON.stringify(profile));

            try {
                const res = await fetch(`${API_BASE}/api/recommendations`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(profile)
                });
                
                if (!res.ok) {
                    throw new Error('AI Matchmaker endpoint returned error status');
                }

                const data = await res.json();
                renderRecommendations(data.recommendations);
                showToast('AI Recommendations created successfully!', 'success');

            } catch (err) {
                console.error('Recommendations failed:', err);
                resultsContainer.innerHTML = `
                    <div class="empty-state">
                        <i class="fa-solid fa-triangle-exclamation empty-icon" style="color: var(--color-danger)"></i>
                        <h4>Matchmaking Failed</h4>
                        <p>An error occurred while calling the recommendation engine. Verify that the backend server is running and configuration keys are set correctly.</p>
                    </div>`;
                showToast('Failed to compile recommendations.', 'error');
            } finally {
                submitBtn.disabled = false;
                submitBtn.innerHTML = originalBtnHtml;
            }
        });
    }

    function renderRecommendations(matches) {
        const resultsContainer = document.getElementById('recommendations-results-container');
        resultsContainer.innerHTML = '';

        if (!matches || matches.length === 0) {
            resultsContainer.innerHTML = `
                <div class="empty-state">
                    <i class="fa-solid fa-clipboard-question empty-icon"></i>
                    <h4>No Matches Qualified</h4>
                    <p>None of the scholarships in our database match your profile restrictions. Try adjusting your GPA inputs or broadening your interests criteria.</p>
                </div>`;
            return;
        }

        matches.forEach(item => {
            const s = item.scholarship;
            const matchCard = document.createElement('div');
            matchCard.className = 'match-card';
            
            // Build action steps HTML checklist
            let checklistHtml = '';
            if (item.action_steps && item.action_steps.length > 0) {
                checklistHtml = `
                    <div class="match-checklist">
                        <h5>AI Tailored Checklist</h5>
                        <ul class="checklist-items">
                `;
                item.action_steps.forEach((step, idx) => {
                    const stepId = `step-${s.id}-${idx}`;
                    checklistHtml += `
                        <li>
                            <label class="checklist-item" for="${stepId}">
                                <input type="checkbox" id="${stepId}">
                                <span>${step}</span>
                            </label>
                        </li>
                    `;
                });
                checklistHtml += `</ul></div>`;
            }

            matchCard.innerHTML = `
                <div class="match-header-row">
                    <div class="match-title-group">
                        <h4 style="cursor:pointer;" class="match-card-title-link">${s.title}</h4>
                        <span class="match-provider">${s.provider}</span>
                    </div>
                    <div class="match-badge-group">
                        <span class="match-percentage-badge">${item.match_score}% Match</span>
                    </div>
                </div>
                <div class="match-rationale-box">
                    <i class="fa-solid fa-sparkles" style="color: var(--color-purple); margin-right: 6px;"></i>
                    ${item.match_rationale}
                </div>
                ${checklistHtml}
            `;

            // Make the title clickable
            matchCard.querySelector('.match-card-title-link').addEventListener('click', () => {
                openScholarshipDetails(s.id);
            });

            resultsContainer.appendChild(matchCard);
        });
    }

    // --- 7. VIEW: DEADLINES & ALERTS ---
    async function loadDeadlinesView() {
        const container = document.getElementById('timeline-container');
        container.innerHTML = '<div class="loading-spinner"></div>';

        try {
            // Retrieve upcoming deadlines from scholarships
            const res = await fetch(`${API_BASE}/api/scholarships`);
            const data = await res.json();
            
            // Filter only scholarships with valid future deadlines
            const today = new Date();
            today.setHours(0,0,0,0);
            
            const list = data.filter(s => s.deadline && new Date(s.deadline) >= today);
            
            container.innerHTML = '';
            
            if (list.length === 0) {
                container.innerHTML = `
                    <div class="empty-state" style="margin: 40px auto;">
                        <i class="fa-solid fa-calendar-xmark empty-icon"></i>
                        <h4>No Pending Deadlines</h4>
                        <p>There are no active scholarships in the database with future deadlines.</p>
                    </div>`;
                return;
            }

            list.forEach(s => {
                const deadlineDate = new Date(s.deadline);
                const diffDays = Math.ceil((deadlineDate - today) / (1000 * 60 * 60 * 24));
                
                let urgencyClass = 'green';
                if (diffDays <= 30) {
                    urgencyClass = 'red';
                } else if (diffDays <= 60) {
                    urgencyClass = 'yellow';
                }

                const div = document.createElement('div');
                div.className = 'timeline-item';
                div.style.cursor = 'pointer';
                div.addEventListener('click', () => openScholarshipDetails(s.id));
                div.innerHTML = `
                    <div class="timeline-urgency-dot ${urgencyClass}"></div>
                    <div class="timeline-info">
                        <h4>${s.title}</h4>
                        <span class="timeline-provider">by ${s.provider}</span>
                    </div>
                    <div class="timeline-meta">
                        <span class="timeline-date">${formatDateString(s.deadline)}</span>
                        <div class="timeline-days">${diffDays} days remaining</div>
                    </div>
                `;
                container.appendChild(div);
            });

        } catch (err) {
            console.error('Error loading deadlines:', err);
            container.innerHTML = `<p style="text-align: center; color: var(--color-danger);">Error fetching deadlines.</p>`;
        }
    }

    function setupReminders() {
        const form = document.getElementById('reminder-subscription-form');
        const successMsg = document.getElementById('subscription-success-msg');

        form.addEventListener('submit', (e) => {
            e.preventDefault();
            const email = document.getElementById('reminder-email').value;
            successMsg.className = 'alert-success-hidden visible';
            
            showToast(`Subscribed ${email} to deadline alerts successfully!`, 'success');
            
            setTimeout(() => {
                successMsg.className = 'alert-success-hidden';
                form.reset();
            }, 5000);
        });
    }

    // --- 8. VIEW: AI INGESTION ---
    function setupIngestion() {
        const form = document.getElementById('ingest-form');
        const previewContainer = document.getElementById('ingest-preview-container');

        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const submitBtn = document.getElementById('btn-ingest-submit');
            const originalBtnHtml = submitBtn.innerHTML;
            
            const urlVal = document.getElementById('ingest-source-url').value.trim();
            const textVal = document.getElementById('ingest-raw-text').value.trim();
            const saveDb = document.getElementById('ingest-save-db').checked;

            if (!urlVal && !textVal) {
                showToast('Please provide either a Source URL or paste raw web content.', 'error');
                return;
            }

            // Show loading state
            submitBtn.disabled = true;
            submitBtn.innerHTML = `<div class="loading-spinner-small"></div> Analyzing...`;
            previewContainer.innerHTML = `
                <div class="empty-state">
                    <div class="loading-spinner"></div>
                    <h4>AI Engine is Extracting...</h4>
                    <p>Scraping source and passing raw tokens to Gemini. We are extracting fields matching our database schema structure.</p>
                </div>`;

            try {
                const res = await fetch(`${API_BASE}/api/scholarships/ingest-text?save=${saveDb}`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        raw_text: urlVal || textVal, // If URL, backend will scrape. Else raw text
                        source_url: urlVal || null
                    })
                });

                if (!res.ok) {
                    const errData = await res.json();
                    throw new Error(errData.detail || 'Extraction failed');
                }

                const data = await res.json();
                
                renderIngestPreview(data.parsed_scholarship, saveDb);
                showToast(data.message, 'success');
                
                // Clear form inputs on success
                form.reset();

            } catch (err) {
                console.error('Ingestion failed:', err);
                previewContainer.innerHTML = `
                    <div class="empty-state">
                        <i class="fa-solid fa-file-circle-exclamation empty-icon" style="color: var(--color-danger)"></i>
                        <h4>Extraction Failed</h4>
                        <p>${err.message || 'Make sure the Gemini API configuration is functional and the webpage is accessible.'}</p>
                    </div>`;
                showToast('Failed to ingest scholarship data.', 'error');
            } finally {
                submitBtn.disabled = false;
                submitBtn.innerHTML = originalBtnHtml;
            }
        });
    }

    function renderIngestPreview(s, isSaved) {
        const previewContainer = document.getElementById('ingest-preview-container');
        if (!s) {
            previewContainer.innerHTML = `<div class="empty-state"><h4>No data parsed.</h4></div>`;
            return;
        }

        const dateFormatted = s.deadline ? formatDateString(s.deadline) : 'TBD';

        previewContainer.innerHTML = `
            <div style="margin-bottom: 12px; font-size: 13px; color: var(--color-green); font-weight: 500;">
                <i class="fa-solid fa-circle-check"></i> ${isSaved ? 'Successfully Saved to Database' : 'Parsed Structure (Not Saved)'}
            </div>
            <div class="preview-grid">
                <div class="preview-field">
                    <label>Scholarship Name</label>
                    <div>${s.title}</div>
                </div>
                <div class="preview-field">
                    <label>Provider</label>
                    <div>${s.provider}</div>
                </div>
                <div class="preview-field" style="display:flex; justify-content:space-between; gap:16px;">
                    <div style="flex:1;">
                        <label>Award Value</label>
                        <div style="color: var(--color-green); font-weight: 600;">${s.amount}</div>
                    </div>
                    <div style="flex:1;">
                        <label>Parsed Deadline</label>
                        <div>${dateFormatted}</div>
                    </div>
                </div>
                <div class="preview-field" style="display:flex; justify-content:space-between; gap:16px;">
                    <div style="flex:1;">
                        <label>Level / State</label>
                        <div>${s.education_level} / ${s.location}</div>
                    </div>
                    <div style="flex:1;">
                        <label>Category</label>
                        <div>${s.category}</div>
                    </div>
                </div>
                <div class="preview-field" style="display:flex; justify-content:space-between; gap:16px;">
                    <div style="flex:1;">
                        <label>Min GPA</label>
                        <div>${s.min_gpa !== null ? s.min_gpa : 'None'}</div>
                    </div>
                    <div style="flex:1;">
                        <label>Income Ceiling</label>
                        <div>${s.max_income !== null ? `$${s.max_income.toLocaleString()}` : 'None'}</div>
                    </div>
                </div>
                <div class="preview-field">
                    <label>Eligibility Requirements</label>
                    <div style="font-size:12px; color: var(--text-secondary);">${s.eligibility_criteria || 'None listed'}</div>
                </div>
                <div class="preview-field">
                    <label>Application Steps</label>
                    <div style="font-size:12px; color: var(--text-secondary);">${s.application_steps || 'None listed'}</div>
                </div>
                <div class="preview-field ai-summary-field">
                    <label><i class="fa-solid fa-sparkles"></i> AI Summary Analysis</label>
                    <div style="font-size:12px;">${s.ai_summary || 'No AI commentary created.'}</div>
                </div>
            </div>
        `;
    }

    // --- 9. HELPERS / UTILITIES ---
    function formatCurrency(val) {
        return new Intl.NumberFormat('en-US', {
            style: 'currency',
            currency: 'USD',
            maximumFractionDigits: 0
        }).format(val);
    }

    function formatDateString(isoString) {
        if (!isoString) return '';
        const d = new Date(isoString);
        // Correct timezone shift
        const userTimezoneOffset = d.getTimezoneOffset() * 60000;
        const correctedDate = new Date(d.getTime() + userTimezoneOffset);
        
        return correctedDate.toLocaleDateString('en-US', {
            year: 'numeric',
            month: 'short',
            day: 'numeric'
        });
    }

    function showToast(message, type = 'info') {
        const container = document.getElementById('toast-container');
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        
        let icon = '<i class="fa-solid fa-circle-info"></i>';
        if (type === 'success') icon = '<i class="fa-solid fa-circle-check"></i>';
        if (type === 'error') icon = '<i class="fa-solid fa-circle-xmark"></i>';

        toast.innerHTML = `
            ${icon}
            <span>${message}</span>
        `;
        
        container.appendChild(toast);
        
        // Remove toast after 4s
        setTimeout(() => {
            toast.style.animation = 'fadeIn 0.3s reverse';
            setTimeout(() => {
                toast.remove();
            }, 300);
        }, 4000);
    }
});
