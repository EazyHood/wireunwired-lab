//! Bounded fast path for small inputs on a host where memory.grow is disabled.
//! A Wasm instance is single-threaded and solve() never calls back into the host.
//! Objects using these bytes are dropped before another invocation starts.
use std::alloc::{GlobalAlloc, Layout, System};
use std::ptr::addr_of_mut;

pub struct Session;
const BYTES: usize = 26 * 1024;
static mut SPACE: [u8; BYTES] = [0; BYTES];
static mut USED: usize = 0;
static mut HOST_LIMIT: usize = usize::MAX;

pub fn host_limit() -> usize {
    let size = std::arch::wasm32::memory_size(0).saturating_mul(65536);
    unsafe { size.min(HOST_LIMIT) }
}

#[global_allocator]
static TEMP: Session = Session;

pub fn reset() {
    // Called only as the very first operation in solve().
    unsafe { USED = 0 }
}

unsafe impl GlobalAlloc for Session {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let start = addr_of_mut!(SPACE).cast::<u8>();
        let offset = USED + start.add(USED).align_offset(layout.align());
        if offset <= BYTES && layout.size() <= BYTES - offset {
            USED = offset + layout.size();
            start.add(offset)
        } else {
            // A growable host can still process larger sheets.
            HOST_LIMIT = host_limit();
            System.alloc(layout)
        }
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        let offset = (ptr as usize).wrapping_sub(addr_of_mut!(SPACE) as usize);
        if offset >= BYTES {
            System.dealloc(ptr, layout);
        } else if offset + layout.size() == USED {
            USED = offset;
        }
    }
}
