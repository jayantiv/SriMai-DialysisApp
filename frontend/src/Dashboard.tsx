import { useEffect, useState } from 'react'
import { Badge, Button, Card, Group, Stack, Text, Title } from '@mantine/core'
import { IconMicrophone } from '@tabler/icons-react'

const API_BASE = '/api'

interface PatientStatus {
  patient_id: string
  status: string
  risk_alert: string
  last_session_summary: string | null
}

export default function Dashboard() {
  const [status, setStatus] = useState<PatientStatus | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [recording, setRecording] = useState(false)

  useEffect(() => {
    let cancelled = false
    async function fetchStatus() {
      try {
        const res = await fetch(`${API_BASE}/patient/status?patient_id=default`)
        if (!res.ok) throw new Error(res.statusText)
        const data = await res.json()
        if (!cancelled) setStatus(data)
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : 'Failed to fetch')
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    fetchStatus()
    return () => { cancelled = true }
  }, [])

  const handleVoiceNote = () => {
    setRecording((prev) => !prev)
    // Placeholder: simulate recording (no actual recording implemented)
    if (!recording) {
      setTimeout(() => setRecording(false), 3000)
    }
  }

  const isHighRisk = status?.risk_alert === 'High Risk'

  return (
    <Stack gap="lg">
      <Title order={2}>Patient Dashboard</Title>

      {loading && <Text c="dimmed">Loading patient status…</Text>}
      {error && (
        <Text c="red">Error: {error}. Ensure the FastAPI backend is running on port 8000.</Text>
      )}

      {status && (
        <Card shadow="sm" padding="lg" radius="md" withBorder>
          <Stack gap="sm">
            <Group justify="space-between">
              <Text fw={600}>Patient ID</Text>
              <Text>{status.patient_id}</Text>
            </Group>
            <Group justify="space-between">
              <Text fw={600}>Status</Text>
              <Text>{status.status}</Text>
            </Group>
            <Group justify="space-between">
              <Text fw={600}>Risk Alert</Text>
              {isHighRisk ? (
                <Badge color="red" size="lg">High Risk</Badge>
              ) : (
                <Badge color="green" size="lg">Normal</Badge>
              )}
            </Group>
            {status.last_session_summary && (
              <Stack gap={4}>
                <Text fw={600}>Last session</Text>
                <Text size="sm" c="dimmed">{status.last_session_summary}</Text>
              </Stack>
            )}
          </Stack>
        </Card>
      )}

      <Card shadow="sm" padding="lg" radius="md" withBorder>
        <Stack gap="sm">
          <Text fw={600}>Voice Note</Text>
          <Text size="sm" c="dimmed">
            Record a voice note (placeholder — recording not implemented).
          </Text>
          <Button
            leftSection={<IconMicrophone size={18} />}
            variant={recording ? 'filled' : 'light'}
            color={recording ? 'red' : 'blue'}
            onClick={handleVoiceNote}
          >
            {recording ? 'Recording…' : 'Voice Note'}
          </Button>
        </Stack>
      </Card>
    </Stack>
  )
}
