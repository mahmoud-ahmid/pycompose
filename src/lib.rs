use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use serde::Serialize;
use std::collections::HashMap;
use taffy::prelude::*;

#[cfg(feature = "gpu")]
mod gpu;

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct NodeStyle {
    pub flex_direction: String,
    pub gap: f32,
    pub padding: f32,
    pub width: Option<f32>,
    pub height: Option<f32>,
    pub bg_color: String,
    pub text_color: String,
    pub corner_radius: f32,
    pub font_size: f32,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct LayoutRect {
    pub x: f32,
    pub y: f32,
    pub width: f32,
    pub height: f32,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct RenderNode {
    pub id: u64,
    pub kind: String,
    pub text: String,
    pub parent: Option<u64>,
    pub style: NodeStyle,
    pub rect: LayoutRect,
}

#[derive(Clone, Debug, Serialize)]
pub struct DiffPatch {
    pub op: String,
    pub id: u64,
    pub node: Option<RenderNode>,
}

#[pyclass]
pub struct Engine {
    taffy: TaffyTree<()>,
    id_to_taffy: HashMap<u64, NodeId>,
    nodes: HashMap<u64, RenderNode>,
    order: Vec<u64>,
    root_id: Option<u64>,
    next_id: u64,
    prev_snapshot: HashMap<u64, RenderNode>,
    frame_version: u64,
}

#[pymethods]
impl Engine {
    #[new]
    fn new() -> Self {
        Self {
            taffy: TaffyTree::new(),
            id_to_taffy: HashMap::new(),
            nodes: HashMap::new(),
            order: Vec::new(),
            root_id: None,
            next_id: 1,
            prev_snapshot: HashMap::new(),
            frame_version: 0,
        }
    }

    fn has_gpu_backend(&self) -> bool {
        cfg!(feature = "gpu")
    }

    fn begin_frame(&mut self) {
        self.prev_snapshot = self.nodes.clone();
        self.taffy.clear();
        self.id_to_taffy.clear();
        self.nodes.clear();
        self.order.clear();
        self.root_id = None;
        self.next_id = 1;
    }

    #[pyo3(signature = (kind, text="", parent=None, flex_direction="column", gap=8.0, padding=0.0, width=None, height=None, bg_color="#00000000", text_color="#FFFFFFFF", corner_radius=0.0, font_size=16.0))]
    fn add_node(
        &mut self,
        kind: &str,
        text: &str,
        parent: Option<u64>,
        flex_direction: &str,
        gap: f32,
        padding: f32,
        width: Option<f32>,
        height: Option<f32>,
        bg_color: &str,
        text_color: &str,
        corner_radius: f32,
        font_size: f32,
    ) -> PyResult<u64> {
        let dir = if flex_direction.eq_ignore_ascii_case("row") {
            FlexDirection::Row
        } else {
            FlexDirection::Column
        };
        let size = Size {
            width: width.map(length).unwrap_or_else(auto),
            height: height.map(length).unwrap_or_else(auto),
        };
        let taffy_style = Style {
            display: Display::Flex,
            flex_direction: dir,
            gap: Size { width: length(gap), height: length(gap) },
            padding: Rect {
                left: length(padding),
                right: length(padding),
                top: length(padding),
                bottom: length(padding),
            },
            size,
            ..Default::default()
        };

        let tid = self
            .taffy
            .new_leaf(taffy_style)
            .map_err(|e| PyValueError::new_err(format!("taffy error: {:?}", e)))?;

        if let Some(pid) = parent {
            if let Some(&ptid) = self.id_to_taffy.get(&pid) {
                self.taffy
                    .add_child(ptid, tid)
                    .map_err(|e| PyValueError::new_err(format!("taffy add_child error: {:?}", e)))?;
            }
        }

        let id = self.next_id;
        self.next_id += 1;
        if self.root_id.is_none() {
            self.root_id = Some(id);
        }

        self.id_to_taffy.insert(id, tid);
        self.order.push(id);
        self.nodes.insert(
            id,
            RenderNode {
                id,
                kind: kind.to_string(),
                text: text.to_string(),
                parent,
                style: NodeStyle {
                    flex_direction: flex_direction.to_lowercase(),
                    gap,
                    padding,
                    width,
                    height,
                    bg_color: bg_color.to_string(),
                    text_color: text_color.to_string(),
                    corner_radius,
                    font_size,
                },
                rect: LayoutRect { x: 0.0, y: 0.0, width: 0.0, height: 0.0 },
            },
        );
        Ok(id)
    }

    fn commit_layout(&mut self, viewport_w: f32, viewport_h: f32) -> PyResult<String> {
        let root = match self.root_id {
            Some(r) => r,
            None => return Ok("{\"version\":0,\"nodes\":[],\"patches\":[]}".to_string()),
        };
        let root_tid = self.id_to_taffy[&root];

        self.taffy
            .compute_layout(
                root_tid,
                Size {
                    width: AvailableSpace::Definite(viewport_w),
                    height: AvailableSpace::Definite(viewport_h),
                },
            )
            .map_err(|e| PyValueError::new_err(format!("layout error: {:?}", e)))?;

        let mut abs_pos: HashMap<u64, (f32, f32)> = HashMap::new();
        for &id in &self.order {
            let tid = self.id_to_taffy[&id];
            let layout = self.taffy.layout(tid).map_err(|e| PyValueError::new_err(format!("{:?}", e)))?;
            let parent_xy = self.nodes[&id]
                .parent
                .and_then(|p| abs_pos.get(&p).copied())
                .unwrap_or((0.0, 0.0));
            let ax = parent_xy.0 + layout.location.x;
            let ay = parent_xy.1 + layout.location.y;
            abs_pos.insert(id, (ax, ay));

            if let Some(node) = self.nodes.get_mut(&id) {
                node.rect = LayoutRect {
                    x: ax,
                    y: ay,
                    width: layout.size.width,
                    height: layout.size.height,
                };
            }
        }

        let mut patches: Vec<DiffPatch> = Vec::new();
        for &id in &self.order {
            let cur = &self.nodes[&id];
            match self.prev_snapshot.get(&id) {
                None => patches.push(DiffPatch { op: "add".to_string(), id, node: Some(cur.clone()) }),
                Some(prev) if prev != cur => patches.push(DiffPatch { op: "update".to_string(), id, node: Some(cur.clone()) }),
                _ => {}
            }
        }
        for &old_id in self.prev_snapshot.keys() {
            if !self.nodes.contains_key(&old_id) {
                patches.push(DiffPatch { op: "remove".to_string(), id: old_id, node: None });
            }
        }

        self.frame_version += 1;
        let ordered_nodes: Vec<&RenderNode> = self.order.iter().map(|id| &self.nodes[id]).collect();
        let payload = serde_json::json!({
            "version": self.frame_version,
            "nodes": ordered_nodes,
            "patches": patches,
        });
        Ok(payload.to_string())
    }

    #[pyo3(signature = (title="PyCompose GPU", viewport_w=360.0, viewport_h=800.0))]
    fn open_gpu_window(&self, title: &str, viewport_w: f32, viewport_h: f32) -> PyResult<()> {
        #[cfg(feature = "gpu")]
        {
            let nodes: Vec<RenderNode> = self.order.iter().map(|id| self.nodes[id].clone()).collect();
            gpu::run_gpu_window(title, viewport_w, viewport_h, nodes)
                .map_err(PyValueError::new_err)
        }
        #[cfg(not(feature = "gpu"))]
        {
            let _ = (title, viewport_w, viewport_h);
            Err(PyValueError::new_err(
                "This binary was built without `--features gpu`. Build with `cargo build --release --features gpu` on Desktop/CI."
            ))
        }
    }
}

#[pymodule]
fn pycompose_core(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<Engine>()?;
    Ok(())
}
