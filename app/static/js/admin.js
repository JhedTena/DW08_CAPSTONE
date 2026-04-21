// Admin Panel JavaScript
document.addEventListener('DOMContentLoaded', function() {
    
    // Initialize tooltips
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    var tooltipList = tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
    
    // Initialize popovers
    var popoverTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="popover"]'));
    var popoverList = popoverTriggerList.map(function (popoverTriggerEl) {
        return new bootstrap.Popover(popoverTriggerEl);
    });
    
    // Add loading states to buttons
    document.querySelectorAll('.btn').forEach(function(button) {
        button.addEventListener('click', function() {
            if (this.classList.contains('btn-loading')) {
                return; // Prevent multiple clicks
            }
            
            // Add loading state for form submissions
            if (this.type === 'submit' || this.getAttribute('data-loading') === 'true') {
                this.classList.add('btn-loading');
                const originalText = this.innerHTML;
                this.innerHTML = '<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>Loading...';
                this.disabled = true;
                
                // Reset after a delay (for demo purposes)
                setTimeout(() => {
                    this.classList.remove('btn-loading');
                    this.innerHTML = originalText;
                    this.disabled = false;
                }, 3000);
            }
        });
    });
    
    // Smooth scrolling for anchor links
    document.querySelectorAll('a[href^="#"]').forEach(function(anchor) {
        anchor.addEventListener('click', function (e) {
            e.preventDefault();
            const target = document.querySelector(this.getAttribute('href'));
            if (target) {
                target.scrollIntoView({
                    behavior: 'smooth',
                    block: 'start'
                });
            }
        });
    });
    
    // Add confirmation dialogs for destructive actions
    document.querySelectorAll('[data-confirm]').forEach(function(element) {
        element.addEventListener('click', function(e) {
            const message = this.getAttribute('data-confirm') || 'Are you sure you want to proceed?';
            if (!confirm(message)) {
                e.preventDefault();
                return false;
            }
        });
    });
    
    // Auto-hide alerts after 5 seconds
    document.querySelectorAll('.alert').forEach(function(alert) {
        if (!alert.classList.contains('alert-persistent')) {
            setTimeout(function() {
                alert.style.transition = 'opacity 0.5s ease-out';
                alert.style.opacity = '0';
                setTimeout(function() {
                    alert.remove();
                }, 500);
            }, 5000);
        }
    });
    
    // Add table row hover effects
    document.querySelectorAll('.table-hover tbody tr').forEach(function(row) {
        row.addEventListener('mouseenter', function() {
            this.style.backgroundColor = 'rgba(0, 0, 0, 0.02)';
        });
        
        row.addEventListener('mouseleave', function() {
            this.style.backgroundColor = '';
        });
    });
    
    // Add card hover effects
    document.querySelectorAll('.card').forEach(function(card) {
        card.addEventListener('mouseenter', function() {
            this.style.transform = 'translateY(-2px)';
            this.style.boxShadow = '0 0.5rem 1rem rgba(0, 0, 0, 0.15)';
        });
        
        card.addEventListener('mouseleave', function() {
            this.style.transform = '';
            this.style.boxShadow = '';
        });
    });
    
    // Add search functionality for tables
    document.querySelectorAll('.table-search').forEach(function(searchInput) {
        const tableId = searchInput.getAttribute('data-table');
        const table = document.getElementById(tableId);
        
        if (table) {
            searchInput.addEventListener('input', function() {
                const searchTerm = this.value.toLowerCase();
                const rows = table.querySelectorAll('tbody tr');
                
                rows.forEach(function(row) {
                    const text = row.textContent.toLowerCase();
                    if (text.includes(searchTerm)) {
                        row.style.display = '';
                    } else {
                        row.style.display = 'none';
                    }
                });
            });
        }
    });
    
    // Add sort functionality for tables
    document.querySelectorAll('.table-sort').forEach(function(header) {
        header.addEventListener('click', function() {
            const table = this.closest('table');
            const tbody = table.querySelector('tbody');
            const rows = Array.from(tbody.querySelectorAll('tr'));
            const columnIndex = Array.from(this.parentNode.children).indexOf(this);
            const isAscending = this.classList.contains('sort-asc');
            
            // Remove existing sort classes
            this.parentNode.querySelectorAll('th').forEach(th => {
                th.classList.remove('sort-asc', 'sort-desc');
            });
            
            // Add sort class
            this.classList.add(isAscending ? 'sort-desc' : 'sort-asc');
            
            // Sort rows
            rows.sort(function(a, b) {
                const aValue = a.children[columnIndex].textContent.trim();
                const bValue = b.children[columnIndex].textContent.trim();
                
                if (isAscending) {
                    return bValue.localeCompare(aValue);
                } else {
                    return aValue.localeCompare(bValue);
                }
            });
            
            // Reorder rows
            rows.forEach(function(row) {
                tbody.appendChild(row);
            });
        });
    });
    
    // Add print functionality
    document.querySelectorAll('.btn-print').forEach(function(button) {
        button.addEventListener('click', function() {
            window.print();
        });
    });
    
    // Add export functionality (CSV)
    document.querySelectorAll('.btn-export-csv').forEach(function(button) {
        button.addEventListener('click', function() {
            const tableId = this.getAttribute('data-table');
            const table = document.getElementById(tableId);
            
            if (table) {
                exportTableToCSV(table, 'export.csv');
            }
        });
    });
    
    // Helper function to export table to CSV
    function exportTableToCSV(table, filename) {
        const rows = table.querySelectorAll('tr');
        let csv = [];
        
        rows.forEach(function(row) {
            const cols = row.querySelectorAll('td, th');
            const rowData = [];
            
            cols.forEach(function(col) {
                rowData.push('"' + col.textContent.replace(/"/g, '""') + '"');
            });
            
            csv.push(rowData.join(','));
        });
        
        const csvContent = csv.join('\n');
        const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
        const link = document.createElement('a');
        
        if (link.download !== undefined) {
            const url = URL.createObjectURL(blob);
            link.setAttribute('href', url);
            link.setAttribute('download', filename);
            link.style.visibility = 'hidden';
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
        }
    }
    
    // Add responsive table wrapper
    document.querySelectorAll('.table-responsive').forEach(function(wrapper) {
        if (wrapper.scrollWidth > wrapper.clientWidth) {
            wrapper.style.overflowX = 'auto';
        }
    });
    
    // Add loading spinner for page transitions
    document.addEventListener('click', function(e) {
        if (e.target.tagName === 'A' && e.target.href && !e.target.href.includes('#')) {
            const spinner = document.createElement('div');
            spinner.className = 'page-loading-spinner';
            spinner.innerHTML = '<div class="spinner-border text-primary" role="status"><span class="visually-hidden">Loading...</span></div>';
            document.body.appendChild(spinner);
            
            setTimeout(() => {
                if (spinner.parentNode) {
                    spinner.remove();
                }
            }, 1000);
        }
    });
    
    // Add keyboard shortcuts
    document.addEventListener('keydown', function(e) {
        // Ctrl/Cmd + K for search
        if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
            e.preventDefault();
            const searchInput = document.querySelector('.table-search, input[type="search"]');
            if (searchInput) {
                searchInput.focus();
            }
        }
        
        // Ctrl/Cmd + P for print
        if ((e.ctrlKey || e.metaKey) && e.key === 'p') {
            e.preventDefault();
            window.print();
        }
        
        // Escape to close modals
        if (e.key === 'Escape') {
            const modals = document.querySelectorAll('.modal.show');
            modals.forEach(function(modal) {
                const modalInstance = bootstrap.Modal.getInstance(modal);
                if (modalInstance) {
                    modalInstance.hide();
                }
            });
        }
    });
    
    // Add accessibility improvements
    document.querySelectorAll('.card').forEach(function(card) {
        if (!card.getAttribute('tabindex')) {
            card.setAttribute('tabindex', '0');
        }
    });
    
    // Add focus indicators
    document.querySelectorAll('a, button, input, select, textarea').forEach(function(element) {
        element.addEventListener('focus', function() {
            this.style.outline = '2px solid var(--primary-color)';
            this.style.outlineOffset = '2px';
        });
        
        element.addEventListener('blur', function() {
            this.style.outline = '';
            this.style.outlineOffset = '';
        });
    });
    
    // Recent Activity Enhancements
    initializeRecentActivity();
    
    // Dashboard Enhancements
    initializeDashboard();
    
    console.log('Admin panel JavaScript loaded successfully!');
});

// Recent Activity Functions
function initializeRecentActivity() {
    // Refresh activity button
    const refreshBtn = document.getElementById('refreshActivity');
    if (refreshBtn) {
        refreshBtn.addEventListener('click', function() {
            refreshActivityData();
        });
    }
    
    // Toggle view button
    const toggleBtn = document.getElementById('toggleView');
    if (toggleBtn) {
        toggleBtn.addEventListener('click', function() {
            toggleActivityView();
        });
    }
    
    // Add activity item hover effects
    document.querySelectorAll('.activity-item').forEach(function(item) {
        item.addEventListener('mouseenter', function() {
            this.style.transform = 'translateX(4px)';
            this.style.boxShadow = '0 2px 8px rgba(0, 0, 0, 0.1)';
        });
        
        item.addEventListener('mouseleave', function() {
            this.style.transform = '';
            this.style.boxShadow = '';
        });
    });
    
    // Add tab switching animations
    document.querySelectorAll('.activity-tabs .nav-link').forEach(function(tab) {
        tab.addEventListener('click', function() {
            // Add loading state
            const targetPane = document.querySelector(this.getAttribute('data-bs-target'));
            if (targetPane) {
                targetPane.style.opacity = '0.5';
                
                setTimeout(() => {
                    targetPane.style.opacity = '1';
                }, 150);
            }
        });
    });
    
    // Auto-refresh activity every 30 seconds
    setInterval(refreshActivityData, 30000);
}

function refreshActivityData() {
    const refreshBtn = document.getElementById('refreshActivity');
    if (refreshBtn) {
        const icon = refreshBtn.querySelector('i');
        const originalClass = icon.className;
        
        // Add spinning animation
        icon.className = 'bi bi-arrow-clockwise';
        refreshBtn.disabled = true;
        
        // Simulate refresh (in real app, this would make an AJAX call)
        setTimeout(() => {
            icon.className = originalClass;
            refreshBtn.disabled = false;
            
            // Show success feedback
            showActivityNotification('Activity refreshed successfully!', 'success');
        }, 1000);
    }
}

function toggleActivityView() {
    const toggleBtn = document.getElementById('toggleView');
    const activityCard = document.querySelector('.recent-activity-card');
    
    if (toggleBtn && activityCard) {
        const icon = toggleBtn.querySelector('i');
        
        if (activityCard.classList.contains('timeline-view')) {
            // Switch to list view
            activityCard.classList.remove('timeline-view');
            icon.className = 'bi bi-list-ul';
            showActivityNotification('Switched to list view', 'info');
        } else {
            // Switch to timeline view
            activityCard.classList.add('timeline-view');
            icon.className = 'bi bi-clock-history';
            showActivityNotification('Switched to timeline view', 'info');
        }
    }
}

function showActivityNotification(message, type = 'info') {
    const notification = document.createElement('div');
    notification.className = `alert alert-${type} alert-dismissible fade show activity-notification`;
    notification.innerHTML = `
        <i class="bi bi-${type === 'success' ? 'check-circle' : 'info-circle'} me-2"></i>
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    // Add to activity card
    const activityCard = document.querySelector('.recent-activity-card .card-body');
    if (activityCard) {
        activityCard.insertBefore(notification, activityCard.firstChild);
        
        // Auto-remove after 3 seconds
        setTimeout(() => {
            if (notification.parentNode) {
                notification.remove();
            }
        }, 3000);
    }
}

// Add activity filtering
function filterActivityByStatus(status) {
    const activityItems = document.querySelectorAll('.activity-item');
    
    activityItems.forEach(function(item) {
        const statusBadge = item.querySelector('.status-badge');
        if (statusBadge) {
            const itemStatus = statusBadge.textContent.toLowerCase().replace(' ', '_');
            
            if (status === 'all' || itemStatus.includes(status)) {
                item.style.display = 'flex';
            } else {
                item.style.display = 'none';
            }
        }
    });
}

// Add activity search
function searchActivity(query) {
    const activityItems = document.querySelectorAll('.activity-item');
    const searchTerm = query.toLowerCase();
    
    activityItems.forEach(function(item) {
        const title = item.querySelector('.activity-title');
        const user = item.querySelector('.activity-user');
        
        if (title && user) {
            const text = (title.textContent + ' ' + user.textContent).toLowerCase();
            
            if (text.includes(searchTerm)) {
                item.style.display = 'flex';
            } else {
                item.style.display = 'none';
            }
        }
    });
}

// Add CSS for loading spinner and activity enhancements
const style = document.createElement('style');
style.textContent = `
    .page-loading-spinner {
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background: rgba(255, 255, 255, 0.8);
        display: flex;
        justify-content: center;
        align-items: center;
        z-index: 9999;
    }
    
    .btn-loading {
        pointer-events: none;
    }
    
    .table-sort {
        cursor: pointer;
        user-select: none;
    }
    
    .table-sort:hover {
        background-color: rgba(0, 0, 0, 0.05);
    }
    
    .table-sort.sort-asc::after {
        content: ' ▲';
        color: var(--primary-color);
    }
    
    .table-sort.sort-desc::after {
        content: ' ▼';
        color: var(--primary-color);
    }
    
    /* Activity Timeline View */
    .timeline-view .activity-list {
        position: relative;
        padding-left: 2rem;
    }
    
    .timeline-view .activity-list::before {
        content: '';
        position: absolute;
        left: 20px;
        top: 0;
        bottom: 0;
        width: 2px;
        background: linear-gradient(to bottom, var(--primary-color), transparent);
    }
    
    .timeline-view .activity-item {
        position: relative;
        padding-left: 2rem;
        margin-bottom: 1.5rem;
    }
    
    .timeline-view .activity-item::before {
        content: '';
        position: absolute;
        left: -8px;
        top: 20px;
        width: 12px;
        height: 12px;
        border-radius: 50%;
        background: var(--primary-color);
        border: 3px solid white;
        box-shadow: 0 0 0 2px var(--primary-color);
    }
    
    .timeline-view .activity-icon {
        position: absolute;
        left: -2rem;
        top: 0;
        width: 40px;
        height: 40px;
        margin: 0;
    }
    
    .timeline-view .activity-content {
        background: white;
        padding: 1rem;
        border-radius: 0.5rem;
        box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
        border-left: 3px solid var(--primary-color);
    }
    
    /* Activity Notifications */
    .activity-notification {
        position: relative;
        animation: slideInDown 0.3s ease-out;
        margin-bottom: 1rem;
        border: none;
        border-radius: 0.5rem;
    }
    
    @keyframes slideInDown {
        from {
            opacity: 0;
            transform: translateY(-20px);
        }
        to {
            opacity: 1;
            transform: translateY(0);
        }
    }
    
    /* Activity Item Animations */
    .activity-item {
        transition: all 0.3s ease;
    }
    
    .activity-item:hover {
        transform: translateX(4px);
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
    }
    
    /* Refresh Button Animation */
    #refreshActivity i {
        transition: transform 0.3s ease;
    }
    
    #refreshActivity:active i {
        transform: rotate(180deg);
    }
    
    /* Tab Transition Effects */
    .tab-pane {
        transition: opacity 0.15s ease-in-out;
    }
    
    .tab-pane.fade:not(.show) {
        opacity: 0;
    }
    
    .tab-pane.fade.show {
        opacity: 1;
    }
    
    /* Loading States */
    .activity-loading {
        opacity: 0.6;
        pointer-events: none;
    }
    
    .activity-loading::after {
        content: '';
        position: absolute;
        top: 50%;
        left: 50%;
        width: 20px;
        height: 20px;
        margin: -10px 0 0 -10px;
        border: 2px solid var(--primary-color);
        border-radius: 50%;
        border-top-color: transparent;
        animation: spin 1s linear infinite;
    }
    
    @keyframes spin {
        to {
            transform: rotate(360deg);
        }
    }
`;
document.head.appendChild(style);

// Dashboard Functions
function initializeDashboard() {
    // Theme toggle functionality
    const themeToggle = document.getElementById('themeToggle');
    if (themeToggle) {
        themeToggle.addEventListener('click', function() {
            toggleTheme();
        });
    }
    
    // Chart tab switching
    document.querySelectorAll('.chart-tab').forEach(function(tab) {
        tab.addEventListener('click', function() {
            switchChartTab(this);
        });
    });
    
    // Sidebar menu interactions
    document.querySelectorAll('.menu-link').forEach(function(link) {
        link.addEventListener('click', function() {
            // Remove active class from all menu items
            document.querySelectorAll('.menu-link').forEach(function(item) {
                item.classList.remove('active');
            });
            // Add active class to clicked item
            this.classList.add('active');
        });
    });
    
    // Search functionality
    const searchInput = document.querySelector('.search-input');
    if (searchInput) {
        searchInput.addEventListener('input', function() {
            performSearch(this.value);
        });
    }
    
    // Mobile sidebar toggle
    const mobileMenuToggle = document.createElement('button');
    mobileMenuToggle.className = 'mobile-menu-toggle d-lg-none';
    mobileMenuToggle.innerHTML = '<i class="bi bi-list"></i>';
    mobileMenuToggle.style.cssText = `
        position: fixed;
        top: 1rem;
        left: 1rem;
        z-index: 1001;
        background: var(--primary-color);
        color: white;
        border: none;
        border-radius: 0.5rem;
        width: 40px;
        height: 40px;
        display: flex;
        align-items: center;
        justify-content: center;
        box-shadow: 0 2px 10px rgba(0, 0, 0, 0.1);
    `;
    
    mobileMenuToggle.addEventListener('click', function() {
        const sidebar = document.querySelector('.sidebar');
        sidebar.classList.toggle('open');
    });
    
    document.body.appendChild(mobileMenuToggle);
    
    // Close sidebar when clicking outside on mobile
    document.addEventListener('click', function(e) {
        const sidebar = document.querySelector('.sidebar');
        const mobileToggle = document.querySelector('.mobile-menu-toggle');
        
        if (window.innerWidth <= 768 && 
            !sidebar.contains(e.target) && 
            !mobileToggle.contains(e.target) && 
            sidebar.classList.contains('open')) {
            sidebar.classList.remove('open');
        }
    });
    
    // Animate metric cards on load
    animateMetricCards();
    
    // Load real-time data
    loadRealTimeData();
}

function toggleTheme() {
    const themeToggle = document.getElementById('themeToggle');
    const body = document.body;
    const icon = themeToggle.querySelector('i');
    
    if (body.classList.contains('dark-theme')) {
        body.classList.remove('dark-theme');
        icon.className = 'bi bi-sun';
        localStorage.setItem('theme', 'light');
    } else {
        body.classList.add('dark-theme');
        icon.className = 'bi bi-moon';
        localStorage.setItem('theme', 'dark');
    }
}

function switchChartTab(clickedTab) {
    // Remove active class from all tabs
    document.querySelectorAll('.chart-tab').forEach(function(tab) {
        tab.classList.remove('active');
    });
    
    // Add active class to clicked tab
    clickedTab.classList.add('active');
    
    // Get chart type
    const chartType = clickedTab.getAttribute('data-chart');
    
    // Update chart based on tab
    updateChart(chartType);
}

function updateChart(chartType) {
    const chartCanvas = document.getElementById('totalUsersChart');
    if (!chartCanvas) return;
    
    const ctx = chartCanvas.getContext('2d');
    const chart = Chart.getChart(chartCanvas);
    
    if (chart) {
        if (chartType === 'projects') {
            chart.data.datasets[0].data = [5, 8, 12, 15, 18, 22, 25];
            chart.data.datasets[1].data = [3, 6, 9, 12, 15, 18, 20];
            chart.data.datasets[0].label = 'This year';
            chart.data.datasets[1].label = 'Last year';
        } else if (chartType === 'status') {
            chart.data.datasets[0].data = [85, 90, 88, 92, 95, 93, 97];
            chart.data.datasets[1].data = [80, 82, 85, 87, 90, 88, 92];
            chart.data.datasets[0].label = 'This year';
            chart.data.datasets[1].label = 'Last year';
        } else {
            chart.data.datasets[0].data = [12000, 15000, 18000, 22000, 25000, 28000, 30000];
            chart.data.datasets[1].data = [10000, 12000, 14000, 16000, 18000, 20000, 22000];
            chart.data.datasets[0].label = 'This year';
            chart.data.datasets[1].label = 'Last year';
        }
        
        chart.update();
    }
}

function performSearch(query) {
    if (query.length < 2) return;
    
    // Simulate search functionality
    console.log('Searching for:', query);
    
    // In a real application, this would make an AJAX call to search endpoints
    // For now, we'll just show a notification
    showSearchNotification(`Searching for "${query}"...`);
}

function showSearchNotification(message) {
    const notification = document.createElement('div');
    notification.className = 'search-notification';
    notification.textContent = message;
    notification.style.cssText = `
        position: fixed;
        top: 5rem;
        right: 2rem;
        background: var(--primary-color);
        color: white;
        padding: 0.75rem 1rem;
        border-radius: 0.5rem;
        box-shadow: 0 2px 10px rgba(0, 0, 0, 0.1);
        z-index: 1000;
        animation: slideInRight 0.3s ease-out;
    `;
    
    document.body.appendChild(notification);
    
    setTimeout(() => {
        notification.style.animation = 'slideOutRight 0.3s ease-in';
        setTimeout(() => {
            if (notification.parentNode) {
                notification.remove();
            }
        }, 300);
    }, 2000);
}

function animateMetricCards() {
    const metricCards = document.querySelectorAll('.metric-card');
    
    metricCards.forEach(function(card, index) {
        card.style.opacity = '0';
        card.style.transform = 'translateY(20px)';
        
        setTimeout(() => {
            card.style.transition = 'all 0.5s ease';
            card.style.opacity = '1';
            card.style.transform = 'translateY(0)';
        }, index * 100);
    });
}

function loadRealTimeData() {
    // Simulate real-time data updates
    setInterval(() => {
        updateMetricValues();
    }, 30000); // Update every 30 seconds
}

function updateMetricValues() {
    const metricValues = document.querySelectorAll('.metric-value');
    
    metricValues.forEach(function(value) {
        const currentValue = parseInt(value.textContent.replace(/,/g, ''));
        const change = Math.floor(Math.random() * 100) - 50; // Random change between -50 and +50
        const newValue = Math.max(0, currentValue + change);
        
        // Animate the value change
        animateValueChange(value, currentValue, newValue);
    });
}

function animateValueChange(element, startValue, endValue) {
    const duration = 1000;
    const startTime = performance.now();
    
    function updateValue(currentTime) {
        const elapsed = currentTime - startTime;
        const progress = Math.min(elapsed / duration, 1);
        
        const currentValue = Math.floor(startValue + (endValue - startValue) * progress);
        element.textContent = currentValue.toLocaleString();
        
        if (progress < 1) {
            requestAnimationFrame(updateValue);
        }
    }
    
    requestAnimationFrame(updateValue);
}

// Load saved theme on page load
document.addEventListener('DOMContentLoaded', function() {
    const savedTheme = localStorage.getItem('theme');
    const themeToggle = document.getElementById('themeToggle');
    
    if (savedTheme === 'dark' && themeToggle) {
        document.body.classList.add('dark-theme');
        themeToggle.querySelector('i').className = 'bi bi-moon';
    }
});

// Add CSS for new dashboard features
const dashboardStyle = document.createElement('style');
dashboardStyle.textContent = `
    @keyframes slideInRight {
        from {
            opacity: 0;
            transform: translateX(100%);
        }
        to {
            opacity: 1;
            transform: translateX(0);
        }
    }
    
    @keyframes slideOutRight {
        from {
            opacity: 1;
            transform: translateX(0);
        }
        to {
            opacity: 0;
            transform: translateX(100%);
        }
    }
    
    .dark-theme {
        --light-color: #1a202c;
        --dark-color: #f7fafc;
    }
    
    .dark-theme body {
        background-color: #1a202c;
        color: #f7fafc;
    }
    
    .dark-theme .sidebar,
    .dark-theme .top-header,
    .dark-theme .right-sidebar,
    .dark-theme .metric-card,
    .dark-theme .chart-container,
    .dark-theme .traffic-website,
    .dark-theme .marketing-section {
        background: #2d3748;
        border-color: #4a5568;
    }
    
    .dark-theme .search-input {
        background: #4a5568;
        border-color: #4a5568;
        color: #f7fafc;
    }
    
    .dark-theme .search-input:focus {
        background: #2d3748;
        border-color: var(--primary-color);
    }
    
    .dark-theme .menu-link {
        color: #a0aec0;
    }
    
    .dark-theme .menu-link:hover {
        background-color: #4a5568;
        color: var(--primary-color);
    }
    
    .dark-theme .menu-link.active {
        background-color: #2b6cb0;
        color: white;
    }
    
    .dark-theme .metric-value {
        color: #f7fafc;
    }
    
    .dark-theme .metric-label {
        color: #a0aec0;
    }
    
    .dark-theme .chart-title,
    .dark-theme .traffic-title,
    .dark-theme .section-title {
        color: #f7fafc;
    }
    
    .dark-theme .traffic-name {
        color: #e2e8f0;
    }
    
    .dark-theme .notification-text,
    .dark-theme .activity-text,
    .dark-theme .contact-name {
        color: #e2e8f0;
    }
    
    .dark-theme .notification-time,
    .dark-theme .activity-time {
        color: #a0aec0;
    }
    
    .dark-theme .widget-title {
        color: #f7fafc;
        border-bottom-color: #4a5568;
    }
    
    .dark-theme .breadcrumb-item a {
        color: #a0aec0;
    }
    
    .dark-theme .breadcrumb-item.active {
        color: #f7fafc;
    }
    
    .dark-theme .user-name {
        color: #f7fafc;
    }
    
    .dark-theme .dashboard-title {
        color: #f7fafc;
    }
`;
document.head.appendChild(dashboardStyle);
