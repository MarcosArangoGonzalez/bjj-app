package es.udc.bjjapp.backend.rest.dtos;

import com.fasterxml.jackson.annotation.JsonProperty;

/**
 * Geometric heuristics computed by the Python geometry layer from COCO 17-point keypoints.
 * All values are in degrees. Null means the keypoint had insufficient confidence for that frame.
 */
public class JointAnglesDto {

    @JsonProperty("left_elbow_angle")
    private Double leftElbowAngle;

    @JsonProperty("right_elbow_angle")
    private Double rightElbowAngle;

    @JsonProperty("left_knee_angle")
    private Double leftKneeAngle;

    @JsonProperty("right_knee_angle")
    private Double rightKneeAngle;

    @JsonProperty("hip_spine_angle")
    private Double hipSpineAngle;

    @JsonProperty("spine_tilt_angle")
    private Double spineTiltAngle;

    public JointAnglesDto() {}

    public Double getLeftElbowAngle() { return leftElbowAngle; }
    public void setLeftElbowAngle(Double leftElbowAngle) { this.leftElbowAngle = leftElbowAngle; }

    public Double getRightElbowAngle() { return rightElbowAngle; }
    public void setRightElbowAngle(Double rightElbowAngle) { this.rightElbowAngle = rightElbowAngle; }

    public Double getLeftKneeAngle() { return leftKneeAngle; }
    public void setLeftKneeAngle(Double leftKneeAngle) { this.leftKneeAngle = leftKneeAngle; }

    public Double getRightKneeAngle() { return rightKneeAngle; }
    public void setRightKneeAngle(Double rightKneeAngle) { this.rightKneeAngle = rightKneeAngle; }

    public Double getHipSpineAngle() { return hipSpineAngle; }
    public void setHipSpineAngle(Double hipSpineAngle) { this.hipSpineAngle = hipSpineAngle; }

    public Double getSpineTiltAngle() { return spineTiltAngle; }
    public void setSpineTiltAngle(Double spineTiltAngle) { this.spineTiltAngle = spineTiltAngle; }
}
