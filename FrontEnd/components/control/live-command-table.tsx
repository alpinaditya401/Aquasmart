"use client"

import { CommandTable } from "@/components/control/command-table"
import { useCommands } from "@/hooks/use-control"
import type { Command } from "@/lib/api/schemas"

export function LiveCommandTable({
  deviceId,
  commands,
}: {
  deviceId: string
  commands: Command[]
}) {
  const query = useCommands(deviceId, commands)
  return <CommandTable commands={query.data ?? commands} />
}
