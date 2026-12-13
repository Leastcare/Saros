/*
 * SO-101 command limits (rad), copied verbatim from the actuator ctrlrange attributes in
 * third_party/so101/so101.xml lines 255-260 (MuJoCo Menagerie robotstudio_so101 @ 526cc497).
 * Order = actuator order = joint order: shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper.
 * Test U5 checks these float32 values equal float32(MJCF ctrlrange) for every joint. Do not edit by hand
 * without approval; changing limits needs a decision recorded in PROGRESS_CONTEXT.md.
 */
#ifndef SAROS_LIMITS_H
#define SAROS_LIMITS_H

#define SAROS_SO101_LO_INIT {-1.91986f, -1.74533f, -1.69f, -1.65806f, -2.74385f, -0.17453f}
#define SAROS_SO101_HI_INIT {1.91986f, 1.74533f, 1.69f, 1.65806f, 2.84121f, 1.74533f}

#endif
