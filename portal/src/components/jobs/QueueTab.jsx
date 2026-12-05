import React from 'react'
import SubmitForm from '../submit/SubmitForm'
import JobsList from '../jobs/JobsList'
import AutopilotBar from '../jobs/AutopilotBar'

export default function QueueTab() {
  return (
    <div style={{
      display: 'grid',
      gridTemplateColumns: '420px 1fr',
      height: '100%',
      overflow: 'hidden',
    }}>
      {/* Left: Submit */}
      <div style={{
        borderRight: '1px solid var(--line-0)',
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
      }}>
        <div style={{
          padding: '10px 16px',
          borderBottom: '1px solid var(--line-0)',
          fontSize: 10,
          color: 'var(--text-2)',
          letterSpacing: '0.1em',
          flexShrink: 0,
        }}>
          NEW BATCH
        </div>
        <div style={{ flex: 1, overflowY: 'auto', overflowX: 'hidden' }}>
          <SubmitForm />
        </div>
      </div>

      {/* Right: Queue */}
      <div style={{ display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
        <div style={{
          padding: '10px 20px',
          borderBottom: '1px solid var(--line-0)',
          fontSize: 10,
          color: 'var(--text-2)',
          letterSpacing: '0.1em',
          flexShrink: 0,
          display: 'flex',
          alignItems: 'center',
        }}>
          JOB QUEUE
          <AutopilotBar />
        </div>
        <div style={{ flex: 1, overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
          <JobsList />
        </div>
      </div>
    </div>
  )
}
