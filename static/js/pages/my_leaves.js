/**
 * My Leaves Page - JavaScript Module
 * Handles leave applications, approvals, and leave balance management
 */

// Global state for leave types
let leaveTypes = [];

// Prevents duplicate submissions from double-clicks / repeated submits
let submitLeaveInFlight = false;

// Tab management
function setupTabs() {
    const role = Auth.getRole();
    console.log('[MyLeaves] Current user role:', role);

    // Define which roles can see which tabs
    const approvalsRoles = ['hod', 'principal', 'super_admin'];  // NOTE: hr_manager removed from approvals
    const allLeavesRoles = ['hr_manager', 'super_admin'];

    // For super_admin, hide leave-balance, apply-leave, and my-leaves tabs
    if (role === 'super_admin') {
        const tabsToRemove = ['leave-balance', 'apply-leave', 'my-leaves'];
        tabsToRemove.forEach(tabName => {
            const tabBtn = document.querySelector(`.tab-btn[data-tab="${tabName}"]`);
            if (tabBtn) tabBtn.remove();
            const tabContent = document.getElementById(tabName);
            if (tabContent) tabContent.remove();
        });
    }

    // COMPLETELY REMOVE tabs the user shouldn't see from the DOM
    // This prevents API calls from being triggered
    if (!approvalsRoles.includes(role)) {
        // Remove approvals tab button
        const approvalsTabBtn = document.querySelector('.tab-btn[data-tab="approvals"]');
        if (approvalsTabBtn) approvalsTabBtn.remove();

        // Remove approvals tab content
        const approvalsTabContent = document.getElementById('approvals');
        if (approvalsTabContent) approvalsTabContent.remove();
    }

    if (!allLeavesRoles.includes(role)) {
        // Remove all-leaves tab button
        const allLeavesTabBtn = document.querySelector('.tab-btn[data-tab="all-leaves"]');
        if (allLeavesTabBtn) allLeavesTabBtn.remove();

        // Remove all-leaves tab content
        const allLeavesTabContent = document.getElementById('all-leaves');
        if (allLeavesTabContent) allLeavesTabContent.remove();
    }

    // Setup click listeners ONLY for tabs that still exist in the DOM
    const tabButtons = document.querySelectorAll('.tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');

    tabButtons.forEach(button => {
        button.addEventListener('click', function() {
            const targetTab = this.getAttribute('data-tab');

            // Update button states
            tabButtons.forEach(btn => btn.classList.remove('active'));
            this.classList.add('active');

            // Show/hide content with visibility logic
            tabContents.forEach(content => {
                if (content.id === targetTab) {
                    content.classList.add('active');
                    content.classList.remove('hidden');
                } else {
                    content.classList.remove('active');
                    content.classList.add('hidden');
                }
            });

            // Load data based on tab
            switch(targetTab) {
                case 'leave-balance':
                    loadLeaveBalance();
                    break;
                case 'my-leaves':
                    loadMyLeaves();
                    break;
                case 'approvals':
                    loadApprovals();
                    break;
                case 'all-leaves':
                    loadAllLeaves();
                    break;
            }
        });
    });

    // Set first visible tab as active by default
    if (tabButtons.length > 0) {
        tabButtons[0].click();
    }
}

// Load Leave Types
async function loadLeaveTypes() {
    try {
        const data = await Api.get('/hr/leave-types/');
        leaveTypes = data.results || data || [];
        console.log('[MyLeaves] Loaded leave types:', leaveTypes);
        
        // If API returns empty, use fallback
        if (!leaveTypes || leaveTypes.length === 0) {
            console.warn('[MyLeaves] No leave types returned from API, using fallback');
            leaveTypes = [
                { id: 1, code: 'CL', name: 'Casual Leave' },
                { id: 2, code: 'SL', name: 'Sick Leave' },
                { id: 3, code: 'EL', name: 'Earned Leave' },
                { id: 4, code: 'ML', name: 'Medical Leave' }
            ];
        }
        
        populateLeaveTypesDropdown();
    } catch (error) {
        console.warn('[MyLeaves] Failed to load leave types from API, using fallback:', error);
        // If API fails, use fallback mapping
        // Note: These IDs need to match your database
        leaveTypes = [
            { id: 1, code: 'CL', name: 'Casual Leave' },
            { id: 2, code: 'SL', name: 'Sick Leave' },
            { id: 3, code: 'EL', name: 'Earned Leave' },
            { id: 4, code: 'ML', name: 'Medical Leave' }
        ];
        populateLeaveTypesDropdown();
    }
}

function populateLeaveTypesDropdown() {
    // Try both possible IDs (leave_type and leaveType)
    const select = document.getElementById('leaveType') || document.getElementById('leave_type');
    if (!select) {
        console.warn('[MyLeaves] Leave type dropdown not found');
        return;
    }

    select.innerHTML = '<option value="">Select Leave Type</option>';
    leaveTypes.forEach(lt => {
        const option = document.createElement('option');
        option.value = lt.id;
        option.textContent = `${lt.name} (${lt.code})`;
        option.dataset.code = lt.code;
        select.appendChild(option);
    });
    console.log('[MyLeaves] Populated leave types dropdown with', leaveTypes.length, 'types');
}

async function loadLeaveBalance() {
    try {
        const response = await Api.get('/hr/leave-balance/');
        console.log('[MyLeaves] Leave balance response:', response);

        // Handle different response formats
        const balances = response.results || response.data || response || [];

        // If it's a single object, wrap it in an array
        if (balances && !Array.isArray(balances) && typeof balances === 'object') {
            // Check if it has leave balance properties
            if (balances.leave_type || balances.remaining_days !== undefined) {
                renderLeaveBalance([balances]);
            } else {
                renderLeaveBalance([]);
            }
        } else {
            renderLeaveBalance(balances);
        }
    } catch (error) {
        console.error('[MyLeaves] Error loading leave balance:', error);
        console.error('[MyLeaves] Error status:', error.status);
        console.error('[MyLeaves] Error data:', error.data);

        // Show user-friendly error message
        const container = document.getElementById('leave-balance-container');
        if (container) {
            container.innerHTML = `
                <div class="no-data">
                    <p>Unable to load leave balance information.</p>
                    <small class="text-secondary">${error.data?.detail || error.message || 'Please contact HR if this issue persists.'}</small>
                </div>
            `;
        }
    }
}

function renderLeaveBalance(balances) {
    const container = document.getElementById('leave-balance-container');
    if (!container) return;

    let html = '<div class="balance-grid">';

    if (balances && balances.length > 0) {
        balances.forEach(balance => {
            const percentage = balance.total_days > 0
                ? (balance.remaining_days / balance.total_days) * 100
                : 0;

            html += `
                <div class="balance-card">
                    <div class="balance-type">${balance.leave_type || 'Annual Leave'}</div>
                    <div class="balance-days">
                        <span class="remaining">${balance.remaining_days || 0}</span>
                        <span class="separator">/</span>
                        <span class="total">${balance.total_days || 0}</span>
                    </div>
                    <div class="balance-label">Days Remaining</div>
                    <div class="progress-bar">
                        <div class="progress-fill" style="width: ${percentage}%"></div>
                    </div>
                </div>
            `;
        });
    } else {
        html += '<div class="no-data">No leave balance information available.</div>';
    }

    html += '</div>';
    container.innerHTML = html;
}

// Submit Leave Application
async function submitLeave(event) {
    event.preventDefault();

    if (submitLeaveInFlight) return;
    submitLeaveInFlight = true;

    const form = event.target;
    const submitBtn = form.querySelector('button[type="submit"]');
    if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Submitting...';
    }
    const formData = new FormData(form);

    const startDate = formData.get('start_date');
    const endDate = formData.get('end_date');
    const leaveTypeId = formData.get('leave_type');

    // Validate dates
    if (!startDate || !endDate) {
        showErrorMessage('Please select both start and end dates.');
        return;
    }

    const totalDays = calculateDays(startDate, endDate);
    if (totalDays <= 0) {
        showErrorMessage('End date must be after start date.');
        return;
    }

    const leaveData = {
        leave_type: parseInt(leaveTypeId),
        from_date: startDate,
        to_date: endDate,
        total_days: totalDays,
        reason: formData.get('reason'),
        contact_during_leave: '',
        address_during_leave: ''
    };

    try {
        await Api.post('/hr/leave-applications/', leaveData);
        showSuccessMessage('Leave application submitted successfully!');
        form.reset();
        loadMyLeaves(); // Refresh the list
        loadLeaveBalance(); // Update balance
    } catch (error) {
        console.error('Error submitting leave:', error);
        console.error('Error data:', error.data);
        console.error('Full error object:', JSON.stringify(error, null, 2));

        // Handle different error formats
        let errorMsg = 'Failed to submit leave application. Please try again.';

        if (typeof error.data === 'string') {
            errorMsg = error.data;
        } else if (Array.isArray(error.data)) {
            errorMsg = error.data.map(e => typeof e === 'object' ? JSON.stringify(e) : e).join(', ');
        } else if (error.data) {
            if (error.data.detail) {
                errorMsg = error.data.detail;
            } else if (error.data.error) {
                errorMsg = error.data.error;
            } else if (error.data.leave_type) {
                errorMsg = 'Leave Type: ' + (Array.isArray(error.data.leave_type) ? error.data.leave_type.join(', ') : error.data.leave_type);
            } else if (error.data.from_date) {
                errorMsg = 'From Date: ' + (Array.isArray(error.data.from_date) ? error.data.from_date.join(', ') : error.data.from_date);
            } else if (error.data.non_field_errors) {
                errorMsg = Array.isArray(error.data.non_field_errors) ? error.data.non_field_errors.join(', ') : error.data.non_field_errors;
            } else {
                errorMsg = JSON.stringify(error.data);
            }
        }

        showErrorMessage(errorMsg);
    } finally {
        submitLeaveInFlight = false;
        if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.innerHTML = '<i class="fas fa-paper-plane"></i> Submit Application';
        }
    }
}

// Load My Leaves
async function loadMyLeaves(filters = {}) {
    try {
        const data = await Api.get('/hr/leave-applications/my-leaves/', filters);
        renderMyLeavesTable(data.results || data);
    } catch (error) {
        console.error('Error loading my leaves:', error);
        showErrorMessage(error.data?.detail || 'Failed to load leave applications. Please try again.');
    }
}

// Filter My Leaves
function filterMyLeaves() {
    const filters = {};

    // Get status filter
    const statusFilter = document.getElementById('myLeavesStatusFilter');
    if (statusFilter && statusFilter.value) {
        filters.status = statusFilter.value;
    }

    // Get type filter
    const typeFilter = document.getElementById('myLeavesTypeFilter');
    if (typeFilter && typeFilter.value) {
        filters.leave_type = typeFilter.value;
    }

    console.log('[MyLeaves] Applying my leaves filters:', filters);
    loadMyLeaves(filters);
}

function renderMyLeavesTable(leaves) {
    const tbody = document.getElementById('my-leaves-table-body');
    if (!tbody) return;

    if (!leaves || leaves.length === 0) {
        tbody.innerHTML = '<tr><td colspan="8" class="no-data">No leave applications found.</td></tr>';
        return;
    }

    tbody.innerHTML = leaves.map(leave => `
        <tr class="${getStatusClass(leave.status)}">
            <td>#${leave.id}</td>
            <td>${formatDate(leave.from_date)}</td>
            <td>${formatDate(leave.to_date)}</td>
            <td>${leave.total_days || '-'}</td>
            <td>${leave.leave_type_name || leave.leave_type || 'Annual Leave'}</td>
            <td>
                <span class="status-badge ${getStatusClass(leave.status)}">
                    ${formatStatus(leave.status)}
                </span>
            </td>
            <td>${truncateText(leave.reason, 30)}</td>
            <td>${formatDate(leave.applied_at)}</td>
        </tr>
    `).join('');
}

// Load Pending Approvals (for managers)
async function loadApprovals() {
    try {
        const data = await Api.get('/hr/leave-applications/pending-approvals/');
        renderApprovalsTable(data.results || data);
    } catch (error) {
        console.error('Error loading approvals:', error);
        showErrorMessage(error.data?.detail || 'Failed to load pending approvals. Please try again.');
    }
}

function renderApprovalsTable(applications) {
    const tbody = document.getElementById('approvals-table-body');
    if (!tbody) return;

    if (!applications || applications.length === 0) {
        tbody.innerHTML = '<tr><td colspan="9" class="no-data">No pending approvals found.</td></tr>';
        return;
    }

    tbody.innerHTML = applications.map(app => {
        const emp = app.employee_details || {};
        const user = emp.user_details || {};
        const empName = user.first_name && user.last_name
            ? `${user.first_name} ${user.last_name}`
            : app.employee_name || 'Unknown';

        return `
            <tr>
                <td>#${app.id}</td>
                <td>${empName}</td>
                <td>${formatDate(app.from_date)}</td>
                <td>${formatDate(app.to_date)}</td>
                <td>${app.total_days || '-'}</td>
                <td>${app.leave_type_name || app.leave_type || 'Annual Leave'}</td>
                <td>${truncateText(app.reason, 30)}</td>
                <td>${formatDate(app.applied_at)}</td>
                <td class="actions">
                    <button class="btn-approve" onclick="approveLeave(${app.id})">
                        Approve
                    </button>
                    <button class="btn-reject" onclick="showRejectModal(${app.id})">
                        Reject
                    </button>
                </td>
            </tr>
        `;
    }).join('');
}

// Approve Leave
async function approveLeave(id) {
    if (!confirm('Are you sure you want to approve this leave application?')) {
        return;
    }

    try {
        const result = await Api.post(`/hr/leave-applications/${id}/approve/`, {});
        showSuccessMessage(result?.message || 'Leave application approved successfully!');
        loadApprovals(); // Refresh the list
    } catch (error) {
        console.error('Error approving leave:', error);
        showErrorMessage(error.data?.error || error.data?.detail || 'Failed to approve leave. Please try again.');
    }
}

// Show Reject Modal
function showRejectModal(id) {
    const modal = document.getElementById('reject-modal');
    if (!modal) {
        console.error('Reject modal not found');
        return;
    }

    // Store the ID for later use
    modal.setAttribute('data-leave-id', id);
    modal.classList.remove('hidden');
    modal.classList.add('active');

    // Focus on textarea
    const textarea = modal.querySelector('textarea[name="rejection_reason"]');
    if (textarea) {
        textarea.focus();
    }
}

// Hide Reject Modal
function hideRejectModal() {
    const modal = document.getElementById('reject-modal');
    if (!modal) return;

    modal.classList.add('hidden');
    modal.classList.remove('active');

    // Clear the form
    const form = modal.querySelector('form');
    if (form) {
        form.reset();
    }
}

// Reject Leave
async function rejectLeave(event) {
    event.preventDefault();

    const modal = document.getElementById('reject-modal');
    const leaveId = modal.getAttribute('data-leave-id');
    const form = event.target;
    const reason = form.querySelector('textarea[name="rejection_reason"]').value;

    if (!reason.trim()) {
        showErrorMessage('Please provide a reason for rejection.');
        return;
    }

    try {
        const result = await Api.post(`/hr/leave-applications/${leaveId}/reject/`, { rejection_reason: reason });
        showSuccessMessage(result?.message || 'Leave application rejected successfully!');
        hideRejectModal();
        loadApprovals(); // Refresh the list
    } catch (error) {
        console.error('Error rejecting leave:', error);
        showErrorMessage(error.data?.error || error.data?.detail || 'Failed to reject leave. Please try again.');
    }
}

// Load All Leaves (with filters)
async function loadAllLeaves(filters = {}) {
    try {
        const data = await Api.get('/hr/leave-applications/all/', filters);
        renderAllLeavesTable(data.results || data);
    } catch (error) {
        console.error('Error loading all leaves:', error);
        showErrorMessage(error.data?.detail || 'Failed to load leave records. Please try again.');
    }
}

// Filter All Leaves
function filterAllLeaves() {
    const filters = {};

    // Get department filter
    const deptFilter = document.getElementById('allLeavesDeptFilter');
    if (deptFilter && deptFilter.value) {
        filters.department = deptFilter.value;
    }

    // Get status filter
    const statusFilter = document.getElementById('allLeavesStatusFilter');
    if (statusFilter && statusFilter.value) {
        filters.status = statusFilter.value;
    }

    // Get from date filter
    const fromDate = document.getElementById('allLeavesFromDate');
    if (fromDate && fromDate.value) {
        filters.from_date = fromDate.value;
    }

    // Get to date filter
    const toDate = document.getElementById('allLeavesToDate');
    if (toDate && toDate.value) {
        filters.to_date = toDate.value;
    }

    console.log('[MyLeaves] Applying filters:', filters);
    loadAllLeaves(filters);
}

// Reset All Leaves Filter
function resetAllLeavesFilter() {
    // Reset all filter inputs
    const deptFilter = document.getElementById('allLeavesDeptFilter');
    if (deptFilter) deptFilter.value = '';

    const statusFilter = document.getElementById('allLeavesStatusFilter');
    if (statusFilter) statusFilter.value = '';

    const fromDate = document.getElementById('allLeavesFromDate');
    if (fromDate) fromDate.value = '';

    const toDate = document.getElementById('allLeavesToDate');
    if (toDate) toDate.value = '';

    console.log('[MyLeaves] Filters reset');
    loadAllLeaves();
}

function renderAllLeavesTable(leaves) {
    const tbody = document.getElementById('all-leaves-table-body');
    if (!tbody) return;

    if (!leaves || leaves.length === 0) {
        tbody.innerHTML = '<tr><td colspan="10" class="no-data">No leave records found.</td></tr>';
        return;
    }

    tbody.innerHTML = leaves.map(leave => {
        const emp = leave.employee_details || {};
        const user = emp.user_details || {};
        const empName = user.first_name && user.last_name
            ? `${user.first_name} ${user.last_name}`
            : leave.employee_name || 'Unknown';

        const approver = leave.approved_by_details || {};
        const approverName = approver.first_name && approver.last_name
            ? `${approver.first_name} ${approver.last_name}`
            : leave.approver_name || '-';

        return `
            <tr class="${getStatusClass(leave.status)}">
                <td>#${leave.id}</td>
                <td>${empName}</td>
                <td>${formatDate(leave.from_date)}</td>
                <td>${formatDate(leave.to_date)}</td>
                <td>${leave.total_days || '-'}</td>
                <td>${leave.leave_type_name || leave.leave_type || 'Annual Leave'}</td>
                <td>
                    <span class="status-badge ${getStatusClass(leave.status)}">
                        ${formatStatus(leave.status)}
                    </span>
                </td>
                <td>${truncateText(leave.reason, 30)}</td>
                <td>${approverName}</td>
                <td>${formatDate(leave.applied_at)}</td>
            </tr>
        `;
    }).join('');
}

// Apply Filters for All Leaves
function applyFilters(event) {
    if (event) event.preventDefault();

    const form = document.getElementById('filter-form');
    if (!form) return;

    const filters = {
        status: form.querySelector('[name="status"]')?.value || '',
        leave_type: form.querySelector('[name="leave_type"]')?.value || '',
        start_date_from: form.querySelector('[name="start_date_from"]')?.value || '',
        start_date_to: form.querySelector('[name="start_date_to"]')?.value || '',
        employee: form.querySelector('[name="employee"]')?.value || ''
    };

    // Remove empty filters
    Object.keys(filters).forEach(key => {
        if (!filters[key]) delete filters[key];
    });

    loadAllLeaves(filters);
}

// Reset Filters
function resetFilters(event) {
    if (event) event.preventDefault();

    const form = document.getElementById('filter-form');
    if (form) {
        form.reset();
    }

    loadAllLeaves();
}

// Helper Functions

function formatDate(dateString) {
    if (!dateString) return '-';
    const date = new Date(dateString);
    return date.toLocaleDateString('en-GB', {
        day: '2-digit',
        month: 'short',
        year: 'numeric'
    });
}

function calculateDays(startDate, endDate) {
    if (!startDate || !endDate) return '-';
    const start = new Date(startDate);
    const end = new Date(endDate);
    const diffTime = Math.abs(end - start);
    const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24)) + 1;
    return diffDays;
}

function formatStatus(status) {
    if (!status) return '-';
    return status.charAt(0).toUpperCase() + status.slice(1).replace(/_/g, ' ');
}

function getStatusClass(status) {
    switch(status?.toLowerCase()) {
        case 'approved':
            return 'status-approved';
        case 'rejected':
            return 'status-rejected';
        case 'pending':
            return 'status-pending';
        case 'cancelled':
            return 'status-cancelled';
        default:
            return 'status-unknown';
    }
}

function truncateText(text, maxLength) {
    if (!text) return '-';
    if (text.length <= maxLength) return text;
    return text.substring(0, maxLength) + '...';
}

function showSuccessMessage(message) {
    showNotification(message, 'success');
}

function showErrorMessage(message) {
    showNotification(message, 'error');
}

function showNotification(message, type = 'info') {
    // Remove existing notifications
    const existing = document.querySelector('.notification');
    if (existing) {
        existing.remove();
    }

    // Create notification element
    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.textContent = message;

    // Add to document
    document.body.appendChild(notification);

    // Auto-remove after 5 seconds
    setTimeout(() => {
        notification.classList.add('hidden');
        setTimeout(() => notification.remove(), 300);
    }, 5000);

    // Click to dismiss
    notification.addEventListener('click', () => {
        notification.classList.add('hidden');
        setTimeout(() => notification.remove(), 300);
    });
}

// Form setup
function setupForms() {
    // Leave application form
    const leaveForm = document.getElementById('leave-application-form');
    if (leaveForm) {
        leaveForm.addEventListener('submit', submitLeave);
    }

    // Filter form
    const filterForm = document.getElementById('filter-form');
    if (filterForm) {
        filterForm.addEventListener('submit', applyFilters);
    }

    // Reset filters button
    const resetBtn = document.getElementById('reset-filters-btn');
    if (resetBtn) {
        resetBtn.addEventListener('click', resetFilters);
    }

    // Reject form in modal
    const rejectForm = document.getElementById('reject-form');
    if (rejectForm) {
        rejectForm.addEventListener('submit', rejectLeave);
    }

    // Cancel reject button
    const cancelRejectBtn = document.getElementById('cancel-reject-btn');
    if (cancelRejectBtn) {
        cancelRejectBtn.addEventListener('click', hideRejectModal);
    }

    // Close modal on backdrop click
    const modal = document.getElementById('reject-modal');
    if (modal) {
        modal.addEventListener('click', (e) => {
            if (e.target === modal) {
                hideRejectModal();
            }
        });
    }

    // Setup All Leaves filter event listeners
    setupAllLeavesFilters();
}

// Setup All Leaves filter event listeners
function setupAllLeavesFilters() {
    // Add change event listeners to filter dropdowns for auto-filtering
    const deptFilter = document.getElementById('allLeavesDeptFilter');
    if (deptFilter) {
        deptFilter.addEventListener('change', filterAllLeaves);
    }

    const statusFilter = document.getElementById('allLeavesStatusFilter');
    if (statusFilter) {
        statusFilter.addEventListener('change', filterAllLeaves);
    }

    const fromDate = document.getElementById('allLeavesFromDate');
    if (fromDate) {
        fromDate.addEventListener('change', filterAllLeaves);
    }

    const toDate = document.getElementById('allLeavesToDate');
    if (toDate) {
        toDate.addEventListener('change', filterAllLeaves);
    }

    // Setup My Leaves filter event listeners
    const myLeavesStatusFilter = document.getElementById('myLeavesStatusFilter');
    if (myLeavesStatusFilter) {
        myLeavesStatusFilter.addEventListener('change', filterMyLeaves);
    }

    const myLeavesTypeFilter = document.getElementById('myLeavesTypeFilter');
    if (myLeavesTypeFilter) {
        myLeavesTypeFilter.addEventListener('change', filterMyLeaves);
    }

    // Populate department dropdown
    populateDepartmentDropdown();
}

// Populate department dropdown
async function populateDepartmentDropdown() {
    try {
        const data = await Api.get('/academic/departments/');
        const deptFilter = document.getElementById('allLeavesDeptFilter');
        const pendingDeptFilter = document.getElementById('pendingDeptFilter');
        
        if (deptFilter) {
            deptFilter.innerHTML = '<option value="">All Departments</option>';
            (data.results || data).forEach(dept => {
                const option = document.createElement('option');
                option.value = dept.id;
                option.textContent = dept.name;
                deptFilter.appendChild(option);
            });
        }

        if (pendingDeptFilter) {
            pendingDeptFilter.innerHTML = '<option value="">All Departments</option>';
            (data.results || data).forEach(dept => {
                const option = document.createElement('option');
                option.value = dept.id;
                option.textContent = dept.name;
                pendingDeptFilter.appendChild(option);
            });
        }
    } catch (error) {
        console.error('[MyLeaves] Failed to load departments:', error);
    }
}

// Initialize on DOM ready
async function init() {
    const role = Auth.getRole();
    console.log('[MyLeaves] Initializing for role:', role);

    // Load leave types first (needed for dropdown)
    await loadLeaveTypes();

    setupTabs();
    setupForms();

    // Always load these for employees
    loadLeaveBalance();
    loadMyLeaves();

    // Only load approvals for authorized roles (hod, principal, super_admin)
    // NOTE: hr_manager can no longer see pending approvals
    if (['hod', 'principal', 'super_admin'].includes(role)) {
        // Only load if the tab still exists in DOM
        if (document.querySelector('.tab-btn[data-tab="approvals"]')) {
            loadApprovals();
        }
    }

    // Only load all leaves for hr_manager and super_admin
    if (['hr_manager', 'super_admin'].includes(role)) {
        // Only load if the tab still exists in DOM
        if (document.querySelector('.tab-btn[data-tab="all-leaves"]')) {
            loadAllLeaves();
        }
    }
}

// DOM Ready
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
} else {
    init();
}

// MyLeaves object for template access
const MyLeaves = {
    init,
    setupTabs,
    submitLeave,
    loadLeaveBalance,
    loadMyLeaves,
    loadApprovals,
    loadAllLeaves,
    approveLeave,
    rejectLeave,
    filterAllLeaves,
    resetAllLeavesFilter,
    closeRejectModal: hideRejectModal
};

// Export for potential module usage
if (typeof module !== 'undefined' && module.exports) {
    module.exports = MyLeaves;
}
