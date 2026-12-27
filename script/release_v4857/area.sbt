Compile / unmanagedSources := {
  val root = baseDirectory.value.getParentFile.getParentFile
  val release = file(sys.env("VEX_AREA_4857"))
  (root / "src/upstream/vexriscv/scala" ** "*.scala").get ++
    (release / "src/area/scala" ** "*.scala").get ++ Seq(
      release / "src/main/scala/vexriscv/demo/DirectApbBridge.scala",
      release / "src/main/scala/vexriscv/demo/HarvardMemoryDecoder.scala",
      release / "script/release_v28/scala/MuraxDataSp4k.scala",
      release / "script/release_v445/MuraxInstructionDualPort.scala"
    )
}
