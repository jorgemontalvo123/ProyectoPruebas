document.addEventListener("DOMContentLoaded", () => {
    const selectProducto = document.getElementById("det-select-producto");
    const inputCantidad = document.getElementById("det-cantidad");
    const inputPrecioVista = document.getElementById("det-precio-vista");
    const inputSubtotalVista = document.getElementById("det-subtotal-vista");
    const formAgregar = document.getElementById("form-agregar-detalle");
    const mensajeError = document.getElementById("det-mensaje-error");

    if (!selectProducto || !formAgregar) return;

    function actualizarVistaCalculo() {
        const opcion = selectProducto.options[selectProducto.selectedIndex];
        const cant = parseInt(inputCantidad.value, 10) || 0;
        if (opcion && opcion.value) {
            const precio = parseInt(opcion.dataset.precio, 10) || 0;
            inputPrecioVista.value = `$${precio}`;
            inputSubtotalVista.value = `$${precio * cant}`;
        } else {
            inputPrecioVista.value = "";
            inputSubtotalVista.value = "";
        }
    }

    selectProducto.addEventListener("change", () => {
        mensajeError.textContent = "";
        const opcion = selectProducto.options[selectProducto.selectedIndex];
        if (opcion && opcion.value) {
            inputCantidad.max = opcion.dataset.stock;
            inputCantidad.value = 1;
        } else {
            inputCantidad.removeAttribute("max");
        }
        actualizarVistaCalculo();
    });

    inputCantidad.addEventListener("input", actualizarVistaCalculo);

    formAgregar.addEventListener("submit", (e) => {
        mensajeError.textContent = "";
        const opcion = selectProducto.options[selectProducto.selectedIndex];
        if (!opcion || !opcion.value) {
            e.preventDefault();
            mensajeError.textContent = "Seleccione un producto válido.";
            return;
        }

        const stock = parseInt(opcion.dataset.stock, 10) || 0;
        const cantidad = parseInt(inputCantidad.value, 10) || 0;

        if (cantidad <= 0) {
            e.preventDefault();
            mensajeError.textContent = "La cantidad debe ser mayor a 0.";
            return;
        }

        if (cantidad > stock) {
            e.preventDefault();
            mensajeError.textContent = `Stock insuficiente en bodega. Disponible: ${stock}.`;
        }
    });
});