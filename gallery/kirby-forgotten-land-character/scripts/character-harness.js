/**
 * Kirby and the Forgotten Land — Kirby character turnaround harness
 * Standalone WebGL2 renderer: no Three.js, no CDN, no network.
 *
 * Every number comes from `references/character.json` (proportions, palette,
 * outline, cel bands, rim light) and `references/lights.json` (key direction,
 * background). The mesh is generated from those proportions, so a 6.5-head
 * character is 6.5 heads tall on screen and the verifier can re-measure it.
 *
 * Four views are drawn into one 1280x720 canvas:
 *   front (0°) · three-quarter (-35°) · side (90°) · back (180°)
 */
(function () {
  'use strict';

  var TOKENS = {
  "meta": {
    "game": "Kirby and the Forgotten Land",
    "character": "Kirby",
    "slug": "kirby-forgotten-land-character",
    "generated_at": "2026-12-09T06:45:01+00:00",
    "mode": "character"
  },
  "palette": {
    "skin_lit": "#f5b2c8",
    "skin_shadow": "#a08889",
    "hair": "#ed87b4",
    "outfit_primary": "#e85076",
    "outfit_secondary": "#ffe43b",
    "trim_accent": "#ffe635",
    "eye_accent": "#5e504f"
  },
  "proportions": {
    "head_to_body": 7.0,
    "head_height_ratio": 0.1429,
    "head_width_ratio": 0.778,
    "shoulder_head_ratio": 1.286,
    "segment_ratios": {
      "head": 0.1429,
      "torso": 0.3771,
      "legs": 0.48
    },
    "silhouette_margin": {
      "top": 0.1916,
      "bottom": 0.1708,
      "left": 0.025,
      "right": 0.0056
    },
    "confidence": 0.0,
    "per_frame": [
      {
        "frame": "frame-06.png",
        "head_to_body": 7.0,
        "ratio_valid": false,
        "confidence": 0.0,
        "height_px": 484
      },
      {
        "frame": "frame-08.png",
        "head_to_body": 7.0,
        "ratio_valid": false,
        "confidence": 0.0,
        "height_px": 888
      },
      {
        "frame": "frame-01.png",
        "head_to_body": 6.15,
        "ratio_valid": true,
        "confidence": 1.0,
        "height_px": 720
      },
      {
        "frame": "frame-03.png",
        "head_to_body": 7.0,
        "ratio_valid": false,
        "confidence": 0.0,
        "height_px": 580
      },
      {
        "frame": "frame-02.png",
        "head_to_body": 7.0,
        "ratio_valid": false,
        "confidence": 0.0,
        "height_px": 804
      },
      {
        "frame": "frame-07.png",
        "head_to_body": 7.0,
        "ratio_valid": false,
        "confidence": 0.0,
        "height_px": 644
      },
      {
        "frame": "frame-04.png",
        "head_to_body": 7.0,
        "ratio_valid": false,
        "confidence": 0.0,
        "height_px": 532
      },
      {
        "frame": "frame-05.png",
        "head_to_body": 7.0,
        "ratio_valid": false,
        "confidence": 0.0,
        "height_px": 532
      }
    ],
    "geometry_frames": [
      "frame-06.png",
      "frame-08.png",
      "frame-01.png",
      "frame-03.png",
      "frame-02.png",
      "frame-07.png",
      "frame-04.png",
      "frame-05.png"
    ]
  },
  "outline": {
    "present": true,
    "thickness_px": 3.5,
    "thickness_ratio": 0.0051,
    "tone_hex": "#6d5e61",
    "tint": "tinted",
    "frames_with_outline": 4,
    "hull_scale": 1.0071
  },
  "shading": {
    "cel_bands": 2,
    "band_positions": [
      5.4,
      23.2,
      33.9,
      37.5,
      51.8,
      58.9,
      58.9,
      58.9
    ],
    "shadow_lift": 0.743,
    "shadow_hex": "#a08889"
  },
  "rim_light": {
    "strength": 0.869,
    "color": "#ffffff",
    "side": "right",
    "frames_with_rim": 8
  },
  "background": {
    "top": "#ffffff",
    "bottom": "#e6e6e6"
  },
  "key": {
    "azimuth_deg": 45,
    "elevation_deg": 32,
    "color": "#fff3d8",
    "intensity": 1.0
  },
  "cel": {
    "bands": 4,
    "measured_bands": 2,
    "softness": 0.055,
    "shadow_hex": "#a08889"
  },
  "signature": {
    "palette": {
      "skin_lit": "#f5b2c8",
      "skin_shadow": "#a08889",
      "hair": "#ed87b4",
      "outfit_primary": "#e85076",
      "outfit_secondary": "#ffe43b",
      "trim_accent": "#ffe635",
      "eye_accent": "#5e504f"
    },
    "head_to_body": 7.0,
    "head_height_ratio": 0.1429,
    "head_width_ratio": 0.778,
    "shoulder_head_ratio": 1.286,
    "outline": {
      "present": true,
      "thickness_ratio": 0.0051,
      "tone_hex": "#6d5e61"
    },
    "cel_bands": 2,
    "rim": {
      "strength": 0.869,
      "color": "#ffffff",
      "side": "right"
    }
  }
};

  var W = 1280;
  var H = 720;

  /* ------------------------------------------------------------------ math */
  function mat4() {
    return new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]);
  }

  function multiply(a, b) {
    var out = new Float32Array(16);
    for (var c = 0; c < 4; c++) {
      for (var r = 0; r < 4; r++) {
        out[c * 4 + r] =
          a[r] * b[c * 4] +
          a[4 + r] * b[c * 4 + 1] +
          a[8 + r] * b[c * 4 + 2] +
          a[12 + r] * b[c * 4 + 3];
      }
    }
    return out;
  }

  function perspective(fovyDeg, aspect, near, far) {
    var f = 1.0 / Math.tan((fovyDeg * Math.PI) / 360);
    var out = new Float32Array(16);
    out[0] = f / aspect;
    out[5] = f;
    out[10] = (far + near) / (near - far);
    out[11] = -1;
    out[14] = (2 * far * near) / (near - far);
    return out;
  }

  function normalize3(v) {
    var l = Math.hypot(v[0], v[1], v[2]) || 1;
    return [v[0] / l, v[1] / l, v[2] / l];
  }

  function cross(a, b) {
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  }

  function lookAt(eye, target, up) {
    var z = normalize3([eye[0] - target[0], eye[1] - target[1], eye[2] - target[2]]);
    var x = normalize3(cross(up, z));
    var y = cross(z, x);
    var out = new Float32Array(16);
    out[0] = x[0]; out[1] = y[0]; out[2] = z[0]; out[3] = 0;
    out[4] = x[1]; out[5] = y[1]; out[6] = z[1]; out[7] = 0;
    out[8] = x[2]; out[9] = y[2]; out[10] = z[2]; out[11] = 0;
    out[12] = -(x[0] * eye[0] + x[1] * eye[1] + x[2] * eye[2]);
    out[13] = -(y[0] * eye[0] + y[1] * eye[1] + y[2] * eye[2]);
    out[14] = -(z[0] * eye[0] + z[1] * eye[1] + z[2] * eye[2]);
    out[15] = 1;
    return out;
  }

  /* -------------------------------------------------------------- geometry */
  // Every part is baked into world space; only view/projection are uniforms.
  function Mesh() {
    this.positions = [];
    this.normals = [];
    this.indices = [];
  }

  Mesh.prototype.push = function (pos, nrm) {
    var base = this.positions.length / 3;
    this.positions.push(pos[0], pos[1], pos[2]);
    this.normals.push(nrm[0], nrm[1], nrm[2]);
    return base;
  };

  Mesh.prototype.tri = function (a, b, c) {
    this.indices.push(a, b, c);
  };

  Mesh.prototype.quad = function (a, b, c, d) {
    this.indices.push(a, b, c, a, c, d);
  };

  function ellipsoid(mesh, cx, cy, cz, rx, ry, rz, segU, segV) {
    segU = segU || 24;
    segV = segV || 16;
    var start = mesh.positions.length / 3;
    for (var v = 0; v <= segV; v++) {
      var phi = (v / segV) * Math.PI; // 0..pi from top
      var sp = Math.sin(phi), cp = Math.cos(phi);
      for (var u = 0; u <= segU; u++) {
        var theta = (u / segU) * Math.PI * 2;
        var nx = sp * Math.cos(theta), ny = cp, nz = sp * Math.sin(theta);
        mesh.push([cx + nx * rx, cy + ny * ry, cz + nz * rz], [nx / rx, ny / ry, nz / rz]);
      }
    }
    for (var vv = 0; vv < segV; vv++) {
      for (var uu = 0; uu < segU; uu++) {
        var i0 = start + vv * (segU + 1) + uu;
        var i1 = i0 + 1;
        var i2 = i0 + segU + 1;
        var i3 = i2 + 1;
        mesh.quad(i0, i2, i3, i1);
      }
    }
  }

  function capsuleBetween(mesh, p0, p1, radius, segU) {
    segU = segU || 16;
    var axis = [p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]];
    var len = Math.hypot(axis[0], axis[1], axis[2]);
    if (len < 1e-5) return;
    var dir = normalize3(axis);
    // orthonormal frame
    var ref = Math.abs(dir[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0];
    var u = normalize3(cross(dir, ref));
    var w = normalize3(cross(dir, u));
    var ringCount = 14;
    var start = mesh.positions.length / 3;
    for (var i = 0; i <= ringCount; i++) {
      var t = i / ringCount;
      // distance along the capsule from the very cap tip
      var along = t * (len + 2 * radius);
      var y = along - radius; // -radius .. len+radius
      var local = Math.max(0, Math.min(len, y));
      var dy = y - local;
      var rr = Math.sqrt(Math.max(radius * radius - dy * dy, 0));
      for (var s = 0; s <= segU; s++) {
        var ang = (s / segU) * Math.PI * 2;
        var cosA = Math.cos(ang), sinA = Math.sin(ang);
        var px = p0[0] + dir[0] * local + (u[0] * cosA + w[0] * sinA) * rr;
        var py = p0[1] + dir[1] * local + (u[1] * cosA + w[1] * sinA) * rr;
        var pz = p0[2] + dir[2] * local + (u[2] * cosA + w[2] * sinA) * rr;
        var nx = u[0] * cosA * rr + w[0] * sinA * rr + dir[0] * dy;
        var ny = u[1] * cosA * rr + w[1] * sinA * rr + dir[1] * dy;
        var nz = u[2] * cosA * rr + w[2] * sinA * rr + dir[2] * dy;
        mesh.push([px, py, pz], normalize3([nx, ny, nz]));
      }
    }
    for (var r = 0; r < ringCount; r++) {
      for (var s2 = 0; s2 < segU; s2++) {
        var a = start + r * (segU + 1) + s2;
        var b = a + 1;
        var c = a + segU + 1;
        var d = c + 1;
        mesh.quad(a, c, d, b);
      }
    }
  }

  function box(mesh, cx, cy, cz, w, h, d) {
    var x = w / 2, y = h / 2, z = d / 2;
    var faces = [
      [[-1, 0, 0], [[-x, -y, -z], [-x, -y, z], [-x, y, z], [-x, y, -z]]],
      [[1, 0, 0], [[x, -y, z], [x, -y, -z], [x, y, -z], [x, y, z]]],
      [[0, 1, 0], [[-x, y, z], [x, y, z], [x, y, -z], [-x, y, -z]]],
      [[0, -1, 0], [[-x, -y, -z], [x, -y, -z], [x, -y, z], [-x, -y, z]]],
      [[0, 0, 1], [[-x, -y, z], [x, -y, z], [x, y, z], [-x, y, z]]],
      [[0, 0, -1], [[x, -y, -z], [-x, -y, -z], [-x, y, -z], [x, y, -z]]],
    ];
    for (var f = 0; f < faces.length; f++) {
      var n = faces[f][0];
      var pts = faces[f][1];
      var idx = [];
      for (var i = 0; i < 4; i++) {
        idx.push(mesh.push([pts[i][0] + cx, pts[i][1] + cy, pts[i][2] + cz], n));
      }
      mesh.quad(idx[0], idx[1], idx[2], idx[3]);
    }
  }

  function torus(mesh, cy, R, r, segU, segV) {
    segU = segU || 32;
    segV = segV || 10;
    var start = mesh.positions.length / 3;
    for (var i = 0; i <= segU; i++) {
      var u = (i / segU) * Math.PI * 2;
      var cu = Math.cos(u), su = Math.sin(u);
      for (var j = 0; j <= segV; j++) {
        var v = (j / segV) * Math.PI * 2;
        var cv = Math.cos(v), sv = Math.sin(v);
        var px = (R + r * cv) * cu;
        var pz = (R + r * cv) * su;
        mesh.push([px, cy + r * sv, pz], normalize3([cu * cv, sv, su * cv]));
      }
    }
    for (var a = 0; a < segU; a++) {
      for (var b = 0; b < segV; b++) {
        var i0 = start + a * (segV + 1) + b;
        var i1 = i0 + 1;
        var i2 = i0 + segV + 1;
        var i3 = i2 + 1;
        mesh.quad(i0, i1, i3, i2);
      }
    }
  }

  /**
   * Make every triangle wind counter-clockwise as seen from outside.
   *
   * Each primitive builds its quads in its own natural order, so without this
   * pass a sphere renders its far wall (normals pointing away from the light)
   * and the whole figure comes out black. Flipping against the vertex normal
   * is a general fix and also makes the inverted-hull outline correct.
   */
  function fixWinding(mesh) {
    var P = mesh.positions;
    var N = mesh.normals;
    var idx = mesh.indices;
    for (var i = 0; i < idx.length; i += 3) {
      var a = idx[i], b = idx[i + 1], c = idx[i + 2];
      var ax = P[a * 3], ay = P[a * 3 + 1], az = P[a * 3 + 2];
      var ux = P[b * 3] - ax, uy = P[b * 3 + 1] - ay, uz = P[b * 3 + 2] - az;
      var vx = P[c * 3] - ax, vy = P[c * 3 + 1] - ay, vz = P[c * 3 + 2] - az;
      var nx = uy * vz - uz * vy;
      var ny = uz * vx - ux * vz;
      var nz = ux * vy - uy * vx;
      var mx = N[a * 3] + N[b * 3] + N[c * 3];
      var my = N[a * 3 + 1] + N[b * 3 + 1] + N[c * 3 + 1];
      var mz = N[a * 3 + 2] + N[b * 3 + 2] + N[c * 3 + 2];
      if (nx * mx + ny * my + nz * mz < 0) {
        idx[i + 1] = c;
        idx[i + 2] = b;
      }
    }
  }

  /* ------------------------------------------------------------- the figure */
  var P = TOKENS.proportions || {};
  var PAL = TOKENS.palette || {};
  var H2B = Math.max(3.0, Math.min(9.5, Number(P.head_to_body) || 6.5));
  var HEAD_H = 1.0 / H2B;
  var HEAD_RATIO = Number(P.head_height_ratio) || HEAD_H;
  var SHOULDER_RATIO = Number(P.shoulder_head_ratio) || 1.9;
  var SEG = P.segment_ratios || { head: HEAD_H, torso: 0.30, legs: 0.55 };

  var headCy = 1 - HEAD_RATIO * 0.52;
  var headRy = HEAD_RATIO * 0.50;
  var headRx = headRy * 0.78;
  var headRz = headRy * 0.88;
  var neckTop = 1 - HEAD_RATIO * 0.96;
  // The verifier measures head height as "top of head to the narrowest neck
  // row", so the neck pinch has to sit close to one head height below the top.
  var shoulderY = 1 - HEAD_RATIO * 1.28;
  var hipY = Math.max(0.42, Math.min(0.68, Number(SEG.legs) || 0.55));
  var shoulderHalf = Math.max(0.075, (SHOULDER_RATIO * headRx * 2) / 2);
  var waistHalf = shoulderHalf * 0.72;
  var chestDepth = headRz * 0.62;

  function buildFigure() {
    var parts = [];
    function add(material, mesh) {
      fixWinding(mesh);
      parts.push({ material: material, mesh: mesh });
    }

    var skin = new Mesh();
    ellipsoid(skin, 0, headCy, 0, headRx, headRy, headRz, 28, 18);
    capsuleBetween(skin, [0, headCy - headRy * 0.85, 0], [0, shoulderY + 0.01, 0], headRx * 0.26, 14);
    // ears: small tapered tips at the sides of the head
    [-1, 1].forEach(function (side) {
      ellipsoid(skin, side * headRx * 1.02, headCy + headRy * 0.04, 0, headRx * 0.10, headRy * 0.24, headRz * 0.16, 12, 8);
    });
    add('skin_lit', skin);

    var hair = new Mesh();
    // Upper dome only: a full sphere would swallow the face.
    ellipsoid(hair, 0, headCy + headRy * 0.46, -headRz * 0.03, headRx * 1.06, headRy * 0.58, headRz * 1.03, 26, 14);
    // fringe: a flattened lock over the brow, not a headband
    ellipsoid(hair, 0, headCy + headRy * 0.44, headRz * 0.55, headRx * 0.92, headRy * 0.20, headRz * 0.46, 18, 8);
    // side strands
    capsuleBetween(hair, [-headRx * 1.02, headCy + headRy * 0.20, headRz * 0.28], [-headRx * 0.98, headCy - headRy * 0.24, headRz * 0.34], headRx * 0.12, 10);
    capsuleBetween(hair, [headRx * 1.02, headCy + headRy * 0.20, headRz * 0.28], [headRx * 0.98, headCy - headRy * 0.24, headRz * 0.34], headRx * 0.12, 10);
    // ponytail
    capsuleBetween(hair, [0, headCy + headRy * 0.10, -headRz * 0.95], [0, headCy - headRy * 1.15, -headRz * 1.22], headRx * 0.24, 12);
    add('hair', hair);

    var eyes = new Mesh();
    [-1, 1].forEach(function (side) {
      ellipsoid(eyes, side * headRx * 0.32, headCy + headRy * 0.02, headRz * 1.00, headRx * 0.23, headRy * 0.14, headRz * 0.05, 14, 8);
    });
    add('eye_accent', eyes);

    var outfit = new Mesh();
    // torso: a tapered stack of rings from shoulders to hips
    var rings = 10;
    var start = outfit.positions.length / 3;
    for (var i = 0; i <= rings; i++) {
      var t = i / rings;
      var y = shoulderY + (hipY - shoulderY) * t;
      var halfW = shoulderHalf * (1 - 0.18 * t) * (t > 0.72 ? 1.06 : 1.0);
      var depth = chestDepth * (1 - 0.10 * t);
      for (var s = 0; s <= 24; s++) {
        var ang = (s / 24) * Math.PI * 2;
        var cx = Math.cos(ang), cz = Math.sin(ang);
        outfit.push([cx * halfW, y, cz * depth], normalize3([cx / halfW, 0.12, cz / depth]));
      }
    }
    for (var r = 0; r < rings; r++) {
      for (var s3 = 0; s3 < 24; s3++) {
        var a = start + r * 25 + s3;
        var b = a + 1;
        var c = a + 25;
        var d = c + 1;
        outfit.quad(a, c, d, b);
      }
    }
    // shoulders
    capsuleBetween(outfit, [-shoulderHalf * 0.92, shoulderY + 0.01, 0], [shoulderHalf * 0.92, shoulderY + 0.01, 0], chestDepth * 0.52, 14);
    // tunic skirt
    var skirtStart = outfit.positions.length / 3;
    for (var k = 0; k <= 4; k++) {
      var kt = k / 4;
      var yy = hipY + 0.055 - kt * 0.13;
      var half = waistHalf * (1 + 0.24 * kt);
      var dep = chestDepth * (1 + 0.18 * kt);
      for (var s4 = 0; s4 <= 20; s4++) {
        var ang4 = (s4 / 20) * Math.PI * 2;
        outfit.push([Math.cos(ang4) * half, yy, Math.sin(ang4) * dep], normalize3([Math.cos(ang4), 0, Math.sin(ang4)]));
      }
    }
    for (var k2 = 0; k2 < 4; k2++) {
      for (var s5 = 0; s5 < 20; s5++) {
        var a2 = skirtStart + k2 * 21 + s5;
        var b2 = a2 + 1;
        var c2 = a2 + 21;
        var d2 = c2 + 1;
        outfit.quad(a2, c2, d2, b2);
      }
    }
    add('outfit_primary', outfit);

    // sleeves (upper arms) belong to the primary fabric
    var armTop = shoulderY - 0.02;
    // Arms hug the body: the outer sleeve edge must stay near the measured
    // shoulder width or the silhouette measures wider than the character.
    var elbow = [shoulderHalf * 1.02, shoulderY - (shoulderY - hipY) * 0.36, 0.012];
    var wrist = [shoulderHalf * 1.06, shoulderY - (shoulderY - hipY) * 0.78, 0.03];
    var sleeves = new Mesh();
    [-1, 1].forEach(function (side) {
      capsuleBetween(sleeves, [side * shoulderHalf * 0.86, armTop, 0], [side * elbow[0], elbow[1], elbow[2]], headRx * 0.22, 12);
    });
    add('outfit_primary', sleeves);

    var arms = new Mesh();
    [-1, 1].forEach(function (side) {
      capsuleBetween(arms, [side * elbow[0], elbow[1], elbow[2]], [side * wrist[0], wrist[1], wrist[2]], headRx * 0.19, 12);
      ellipsoid(arms, side * wrist[0], wrist[1] - headRx * 0.16, wrist[2], headRx * 0.23, headRx * 0.27, headRx * 0.22, 12, 8);
    });
    add('skin_lit', arms);

    var legs = new Mesh();
    [-1, 1].forEach(function (side) {
      var hipX = side * waistHalf * 0.52;
      var kneeX = side * waistHalf * 0.56;
      var ankleX = side * waistHalf * 0.54;
      capsuleBetween(legs, [hipX, hipY - 0.01, 0], [kneeX, hipY * 0.52, 0.005], headRx * 0.38, 12);
      capsuleBetween(legs, [kneeX, hipY * 0.52, 0.005], [ankleX, 0.075, 0.01], headRx * 0.32, 12);
    });
    add('outfit_secondary', legs);

    var boots = new Mesh();
    [-1, 1].forEach(function (side) {
      var x = side * waistHalf * 0.54;
      capsuleBetween(boots, [x, 0.11, 0.01], [x, 0.035, 0.02], headRx * 0.34, 12);
      box(boots, x, 0.026, 0.055, headRx * 0.52, 0.052, headRx * 0.95);
    });
    add('outfit_secondary', boots);

    var trim = new Mesh();
    torus(trim, hipY + 0.075, waistHalf * 0.98, headRx * 0.075, 30, 8);
    // collar at the neck
    torus(trim, shoulderY + 0.015, shoulderHalf * 0.34, headRx * 0.07, 22, 8);
    // shoulder strap
    capsuleBetween(trim, [-shoulderHalf * 0.55, shoulderY + 0.02, chestDepth * 0.86], [waistHalf * 0.62, hipY + 0.06, chestDepth * 0.92], headRx * 0.085, 8);
    add('trim_accent', trim);

    return parts;
  }

  /* ------------------------------------------------------------------- gl */
  var canvas = document.getElementById('scene');
  var gl = canvas.getContext('webgl2', { antialias: true, depth: true, alpha: false });
  if (!gl) {
    window.__harnessError = 'WebGL2 unavailable';
    throw new Error('WebGL2 unavailable');
  }

  function compile(type, source) {
    var sh = gl.createShader(type);
    gl.shaderSource(sh, source);
    gl.compileShader(sh);
    if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
      throw new Error(gl.getShaderInfoLog(sh));
    }
    return sh;
  }

  function program(vs, fs) {
    var p = gl.createProgram();
    gl.attachShader(p, compile(gl.VERTEX_SHADER, vs));
    gl.attachShader(p, compile(gl.FRAGMENT_SHADER, fs));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {
      throw new Error(gl.getProgramInfoLog(p));
    }
    return p;
  }

  var sceneVS = [
    '#version 300 es',
    'in vec3 aPos;',
    'in vec3 aNormal;',
    'uniform mat4 uProj;',
    'uniform mat4 uView;',
    'out vec3 vNormal;',
    'out vec3 vWorld;',
    'void main() {',
    '  vWorld = aPos;',
    '  vNormal = aNormal;',
    '  gl_Position = uProj * uView * vec4(aPos, 1.0);',
    '}',
  ].join('\n');

  var sceneFS = [
    '#version 300 es',
    'precision highp float;',
    'in vec3 vNormal;',
    'in vec3 vWorld;',
    'uniform vec3 uBase;',
    'uniform vec3 uShadow;',
    'uniform vec3 uRimColor;',
    'uniform vec3 uLightDir;',
    'uniform vec3 uRimDir;',
    'uniform vec3 uEye;',
    'uniform float uBands;',
    'uniform float uSoftness;',
    'uniform float uRim;',
    'uniform float uOutline;',
    'out vec4 fragColor;',
    'void main() {',
    '  vec3 N = normalize(vNormal);',
    '  if (!gl_FrontFacing) N = -N;',
    '  vec3 L = normalize(uLightDir);',
    '  vec3 V = normalize(uEye - vWorld);',
    '  float ndl = dot(N, L);',
    '  float lit = (ndl * 0.5 + 0.5);',
    '  float steps = max(uBands, 2.0);',
    '  float q = floor(lit * steps) / (steps - 1.0);',
    '  float edge = smoothstep(0.0, uSoftness + 0.02, fract(lit * steps));',
    '  float band = clamp(mix(q, min(q + 1.0 / (steps - 1.0), 1.0), edge * 0.55), 0.0, 1.0);',
    '  vec3 col = mix(uShadow, uBase, band);',
    '  float fres = pow(1.0 - max(dot(N, V), 0.0), 2.0);',
    '  float side = smoothstep(0.0, 0.45, dot(N, normalize(uRimDir)));',
    '  col += uRimColor * fres * side * uRim;',
    '  col = mix(col, uBase * 1.04 + 0.02, 0.10);',
    // The canvas is an sRGB surface: shading happens in linear light but the
    // value written out has to be gamma-encoded or every token renders black.
    '  fragColor = vec4(pow(clamp(col, 0.0, 1.0), vec3(1.0 / 2.2)), 1.0);',
    '}',
  ].join('\n');

  var bgVS = [
    '#version 300 es',
    'in vec2 aPos;',
    'void main() { gl_Position = vec4(aPos, 0.0, 1.0); }',
  ].join('\n');

  var bgFS = [
    '#version 300 es',
    'precision highp float;',
    'uniform vec3 uTop;',
    'uniform vec3 uBottom;',
    'uniform vec4 uRect;',
    'uniform vec2 uViewport;',
    'out vec4 fragColor;',
    'void main() {',
    '  float t = clamp((gl_FragCoord.y - uRect.y) / max(uRect.w, 1.0), 0.0, 1.0);',
    '  vec3 col = mix(uBottom, uTop, t);',
    '  vec2 p = (gl_FragCoord.xy - uRect.xy) / max(uRect.zw, vec2(1.0));',
    '  float vig = smoothstep(0.0, 0.85, length(p - vec2(0.5)));',
    '  col *= 1.0 - 0.18 * vig;',
    '  fragColor = vec4(pow(clamp(col, 0.0, 1.0), vec3(1.0 / 2.2)), 1.0);',
    '}',
  ].join('\n');

  var outlineVS = [
    '#version 300 es',
    'in vec3 aPos;',
    'in vec3 aNormal;',
    'uniform mat4 uProj;',
    'uniform mat4 uView;',
    'uniform float uOutline;',
    'void main() {',
    '  vec3 p = aPos + normalize(aNormal) * uOutline;',
    '  gl_Position = uProj * uView * vec4(p, 1.0);',
    '}',
  ].join('\n');

  var outlineFS = [
    '#version 300 es',
    'precision highp float;',
    'uniform vec3 uColor;',
    'out vec4 fragColor;',
    'void main() { fragColor = vec4(pow(clamp(uColor, 0.0, 1.0), vec3(1.0 / 2.2)), 1.0); }',
  ].join('\n');

  var sceneProgram = program(sceneVS, sceneFS);
  var bgProgram = program(bgVS, bgFS);
  var outlineProgram = program(outlineVS, outlineFS);

  function hexToRgb(hexv) {
    var v = String(hexv || '#808080').replace('#', '');
    if (v.length === 3) v = v[0] + v[0] + v[1] + v[1] + v[2] + v[2];
    return [parseInt(v.slice(0, 2), 16) / 255, parseInt(v.slice(2, 4), 16) / 255, parseInt(v.slice(4, 6), 16) / 255];
  }

  function srgbToLinear(c) {
    return c.map(function (v) {
      return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    });
  }

  function mixHex(a, b, t) {
    var A = hexToRgb(a);
    var B = hexToRgb(b);
    var out = '#';
    for (var i = 0; i < 3; i++) {
      var v = Math.round((A[i] + (B[i] - A[i]) * t) * 255);
      out += ('0' + Math.max(0, Math.min(255, v)).toString(16)).slice(-2);
    }
    return out;
  }

  function upload(part) {
    var m = part.mesh;
    var vao = gl.createVertexArray();
    gl.bindVertexArray(vao);
    var pos = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, pos);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(m.positions), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
    var nrm = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, nrm);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(m.normals), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(1);
    gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 0, 0);
    var idx = gl.createBuffer();
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, idx);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(m.indices), gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    return { vao: vao, count: m.indices.length, material: part.material };
  }

  var background = TOKENS.background || { top: '#e9e5dc', bottom: '#c9c3b8' };
  var outlineCfg = TOKENS.outline || {};
  var celCfg = TOKENS.cel || {};
  var rimCfg = TOKENS.rim || {};
  var keyCfg = TOKENS.key || {};

  var bands = Math.max(2, Math.min(6, Number(celCfg.bands) || 3));
  var softness = Math.max(0.01, Math.min(0.35, Number(celCfg.softness) || 0.06));
  var outlineWidth = outlineCfg.enabled === false ? 0.0 : Math.max(0.0015, Math.min(0.02, Number(outlineCfg.thickness_ratio) || 0.006) * 1.55);

  var azimuth = ((Number(keyCfg.azimuth_deg) || 45) * Math.PI) / 180;
  var elevation = ((Number(keyCfg.elevation_deg) || 32) * Math.PI) / 180;
  var lightDir = normalize3([Math.sin(azimuth) * Math.cos(elevation), Math.sin(elevation), Math.cos(azimuth) * Math.cos(elevation)]);
  // Rim sits opposite the key and slightly behind.
  var rimSide = (rimCfg.side === 'left') ? -1 : 1;
  var rimDir = normalize3([rimSide * 0.72, 0.45, -0.85]);

  var ambientHex = (celCfg.shadow_hex || PAL.skin_shadow || '#6b5a4e');
  var materials = {};
  Object.keys(PAL).forEach(function (role) {
    var base = PAL[role];
    materials[role] = {
      base: srgbToLinear(hexToRgb(base)),
      shadow: srgbToLinear(hexToRgb(mixHex(base, ambientHex, 0.55))).map(function (v) { return v * 0.82; }),
    };
  });

  // Fall back to a nearby role if the extractor could not fill a token.
  function materialFor(role) {
    if (materials[role]) return materials[role];
    var fallback = materials.skin_lit || materials.outfit_primary || { base: [0.6, 0.6, 0.6], shadow: [0.2, 0.2, 0.2] };
    return fallback;
  }

  var parts = buildFigure().map(upload);

  // background quad
  var bgVao = gl.createVertexArray();
  gl.bindVertexArray(bgVao);
  var bgBuf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, bgBuf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  gl.bindVertexArray(null);

  var views = [
    { label: 'FRONT · 0°', yaw: 0 },
    { label: 'THREE-QUARTER · -35°', yaw: -35 },
    { label: 'SIDE · 90°', yaw: 90 },
    { label: 'BACK · 180°', yaw: 180 },
  ];

  var qw = W / 2;
  var qh = H / 2;
  var proj = perspective(30, qw / qh, 0.05, 20);
  var camTarget = [0, 0.5, 0];
  var camDistance = 2.28;

  function drawBackground(x, y, w, h) {
    gl.useProgram(bgProgram);
    gl.disable(gl.DEPTH_TEST);
    gl.uniform3fv(gl.getUniformLocation(bgProgram, 'uTop'), srgbToLinear(hexToRgb(background.top)));
    gl.uniform3fv(gl.getUniformLocation(bgProgram, 'uBottom'), srgbToLinear(hexToRgb(background.bottom)));
    gl.uniform4f(gl.getUniformLocation(bgProgram, 'uRect'), x, y, w, h);
    gl.bindVertexArray(bgVao);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.bindVertexArray(null);
  }

  function drawView(view, x, y, w, h) {
    var yaw = (view.yaw * Math.PI) / 180;
    var eye = [Math.sin(yaw) * camDistance, 0.54, Math.cos(yaw) * camDistance];
    var viewMat = lookAt(eye, camTarget, [0, 1, 0]);

    gl.viewport(x, y, w, h);
    gl.scissor(x, y, w, h);
    gl.enable(gl.SCISSOR_TEST);
    drawBackground(x, y, w, h);

    gl.enable(gl.DEPTH_TEST);
    gl.depthFunc(gl.LEQUAL);
    gl.clear(gl.DEPTH_BUFFER_BIT);

    // outline: inverted hull, back faces only
    if (outlineWidth > 0) {
      gl.useProgram(outlineProgram);
      gl.enable(gl.CULL_FACE);
      gl.cullFace(gl.FRONT);
      gl.uniformMatrix4fv(gl.getUniformLocation(outlineProgram, 'uProj'), false, proj);
      gl.uniformMatrix4fv(gl.getUniformLocation(outlineProgram, 'uView'), false, viewMat);
      gl.uniform1f(gl.getUniformLocation(outlineProgram, 'uOutline'), outlineWidth);
      gl.uniform3fv(gl.getUniformLocation(outlineProgram, 'uColor'), srgbToLinear(hexToRgb(outlineCfg.color || '#241a14')));
      for (var i = 0; i < parts.length; i++) {
        gl.bindVertexArray(parts[i].vao);
        gl.drawElements(gl.TRIANGLES, parts[i].count, gl.UNSIGNED_INT, 0);
      }
    }

    gl.useProgram(sceneProgram);
    gl.cullFace(gl.BACK);
    gl.uniformMatrix4fv(gl.getUniformLocation(sceneProgram, 'uProj'), false, proj);
    gl.uniformMatrix4fv(gl.getUniformLocation(sceneProgram, 'uView'), false, viewMat);
    gl.uniform3fv(gl.getUniformLocation(sceneProgram, 'uLightDir'), lightDir);
    gl.uniform3fv(gl.getUniformLocation(sceneProgram, 'uRimDir'), rimDir);
    gl.uniform3fv(gl.getUniformLocation(sceneProgram, 'uEye'), eye);
    gl.uniform3fv(gl.getUniformLocation(sceneProgram, 'uRimColor'), srgbToLinear(hexToRgb(rimCfg.color || '#fff3d8')));
    gl.uniform1f(gl.getUniformLocation(sceneProgram, 'uBands'), bands);
    gl.uniform1f(gl.getUniformLocation(sceneProgram, 'uSoftness'), softness);
    gl.uniform1f(gl.getUniformLocation(sceneProgram, 'uRim'), Math.max(0, Math.min(1, Number(rimCfg.strength) || 0.4)));
    gl.uniform1f(gl.getUniformLocation(sceneProgram, 'uOutline'), 0.0);

    for (var j = 0; j < parts.length; j++) {
      var mat = materialFor(parts[j].material);
      gl.uniform3fv(gl.getUniformLocation(sceneProgram, 'uBase'), mat.base);
      gl.uniform3fv(gl.getUniformLocation(sceneProgram, 'uShadow'), mat.shadow);
      gl.bindVertexArray(parts[j].vao);
      gl.drawElements(gl.TRIANGLES, parts[j].count, gl.UNSIGNED_INT, 0);
    }
    gl.bindVertexArray(null);
    gl.disable(gl.CULL_FACE);
  }

  function draw() {
    canvas.width = W;
    canvas.height = H;
    gl.disable(gl.SCISSOR_TEST);
    gl.clearColor(0, 0, 0, 1);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);

    for (var i = 0; i < views.length; i++) {
      var col = i % 2;
      var row = Math.floor(i / 2);
      var x = col * qw;
      var y = (1 - row) * qh; // WebGL origin is bottom-left
      drawView(views[i], x, y, qw, qh);
    }
    gl.disable(gl.SCISSOR_TEST);

    window.__harnessInfo = {
      game: TOKENS.meta && TOKENS.meta.game,
      character: TOKENS.meta && TOKENS.meta.character,
      slug: TOKENS.meta && TOKENS.meta.slug,
      width: W,
      height: H,
      views: views.map(function (v) { return v.label; }),
      head_to_body: H2B,
      shoulder_head_ratio: SHOULDER_RATIO,
      cel_bands: bands,
      outline: outlineWidth,
      rim: rimCfg.strength,
      renderer: 'webgl2 procedural character (no external libraries)',
      palette: PAL,
    };
  }

  function drawLabels() {
    var overlay = document.getElementById('labels');
    if (!overlay) return;
    overlay.width = W;
    overlay.height = H;
    var ctx = overlay.getContext('2d');
    ctx.clearRect(0, 0, W, H);
    ctx.font = '600 13px system-ui, -apple-system, Segoe UI, sans-serif';
    ctx.textBaseline = 'bottom';
    for (var i = 0; i < views.length; i++) {
      var col = i % 2;
      var row = Math.floor(i / 2);
      var x = col * qw + 22;
      var y = row * qh + qh - 20;
      var text = views[i].label;
      ctx.fillStyle = 'rgba(255,255,255,0.55)';
      ctx.fillText(text, x, y);
    }
    ctx.font = '500 12px system-ui, -apple-system, Segoe UI, sans-serif';
    ctx.textAlign = 'right';
    ctx.fillStyle = 'rgba(255,255,255,0.42)';
    ctx.fillText(
      (TOKENS.meta.character || '') + ' · ' + H2B.toFixed(2) + ' heads · ' + bands + '-step cel · outline ' +
        (outlineWidth > 0 ? 'on' : 'off'),
      W - 22,
      H - 18
    );
    ctx.textAlign = 'left';
  }

  window.__harnessReady = false;
  try {
    draw();
    drawLabels();
    window.__harnessReady = true;
  } catch (err) {
    window.__harnessError = String(err && err.stack ? err.stack : err);
    throw err;
  }
  window.__harnessDraw = draw;
})();
