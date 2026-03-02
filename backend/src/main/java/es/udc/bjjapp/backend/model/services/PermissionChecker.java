package es.udc.bjj_app.backend.model.services;

import es.udc.bjj_app.backend.model.entities.User;
import es.udc.bjj_app.backend.model.exceptions.InstanceNotFoundException;

public interface PermissionChecker {

	User checkUser(Long userId) throws InstanceNotFoundException;

}
