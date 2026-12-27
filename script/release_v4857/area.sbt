Compile / unmanagedSources := {
  val root = baseDirectory.value.getParentFile.getParentFile
  (root / "src/upstream/vexriscv/scala" ** "*.scala").get ++
    (root / "src/area/scala" ** "*.scala").get ++
    (root / "src/memory/scala" ** "*.scala").get ++
    (root / "src/bus/scala" ** "*.scala").get
}
