// admin.js

document.addEventListener('DOMContentLoaded', () => {
    // Set default date to a date with exams (2026-01-05)
    const defaultDate = '2026-01-05';
    document.getElementById('statsDate').value = defaultDate;

    // Initial load
    loadStats();
});

function logout() {
    sessionStorage.clear();
    window.location.href = 'login.html';
}

async function loadStats() {
    const date = document.getElementById('statsDate').value;
    const slot = document.getElementById('statsSlot').value;

    try {
        const stats = await ApiService.getAdminStats(date, slot);

        document.getElementById('totalStudents').textContent = stats.total_students_writing || 0;

        const rooms = stats.students_per_room || [];
        document.getElementById('activeRooms').textContent = rooms.length;

        // Build table
        let html = `
            <table style="width: 100%; border-collapse: collapse;">
                <thead>
                    <tr style="text-align: left; border-bottom: 2px solid #f1f5f9;">
                        <th style="padding: 0.75rem;">Room</th>
                        <th style="padding: 0.75rem;">Students Count</th>
                        <th style="padding: 0.75rem;">Avg Load</th>
                    </tr>
                </thead>
                <tbody>
        `;

        if (rooms.length === 0) {
            html += `<tr><td colspan="3" style="padding: 1rem; text-align: center; color: #666;">No activity found.</td></tr>`;
        } else {
            rooms.forEach(r => {
                html += `
                    <tr style="border-bottom: 1px solid #f1f5f9;">
                        <td style="padding: 0.75rem; font-weight: 500;">${r.room_id}</td>
                        <td style="padding: 0.75rem;">${r.count}</td>
                        <td style="padding: 0.75rem;">
                            <div style="width: 100px; height: 6px; background: #e2e8f0; border-radius: 3px; overflow: hidden;">
                                <div style="width: ${Math.min((r.count / 40) * 100, 100)}%; height: 100%; background: var(--primary-color);"></div>
                            </div>
                        </td>
                    </tr>
                `;
            });
        }

        html += `</tbody></table>`;
        document.getElementById('roomStatsTable').innerHTML = html;

    } catch (e) {
        console.error("Failed to load stats", e);
    }
}

async function handleTimetableUpdate(e) {
    e.preventDefault();
    const result = {
        exam_name: e.target.exam_name.value,
        new_date: e.target.new_date.value,
        new_slot: e.target.new_slot.value
    };

    if (!confirm(`Update ${result.exam_name} to ${result.new_date} @ ${result.new_slot}?`)) return;

    try {
        const res = await ApiService.adminUpdateTimetable(result);
        alert(res.message || 'Success');
        loadStats(); // refresh
    } catch (err) {
        alert("Error: " + err.message);
    }
}

async function handleChangeFaculty(e) {
    e.preventDefault();
    const data = {
        exam_date: e.target.date.value,
        exam_slot: e.target.slot.value,
        room_id: e.target.room_id.value,
        new_fac_id: e.target.fac_id.value
    };

    try {
        const res = await ApiService.adminChangeFaculty(data);
        alert(res.message || 'Success');
    } catch (err) {
        alert("Error: " + err.message);
    }
}

async function handleChangeRoom(e) {
    e.preventDefault();
    const data = {
        exam_date: e.target.date.value,
        exam_slot: e.target.slot.value,
        prev_room_number: e.target.prev_room.value,
        new_room_number: e.target.new_room.value
    };

    if (!confirm(`Move students from ${data.prev_room_number} to ${data.new_room_number}? Emails will be sent.`)) return;

    try {
        const res = await ApiService.adminChangeRoom(data);
        alert(`Success! Moved ${res.affected_students} students. Range: ${res.usn_range}`);
        loadStats();
    } catch (err) {
        alert("Error: " + err.message);
    }
}
