import { AppShell } from '@mantine/core'
import Dashboard from './Dashboard'

function App() {
  return (
    <AppShell header={{ height: 56 }} padding="md">
      <AppShell.Header>
        <div style={{ display: 'flex', alignItems: 'center', height: '100%', paddingLeft: 16 }}>
          <strong>Dialysis Application</strong>
        </div>
      </AppShell.Header>
      <AppShell.Main>
        <Dashboard />
      </AppShell.Main>
    </AppShell>
  )
}

export default App
